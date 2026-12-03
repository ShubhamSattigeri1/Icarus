"""Regression tests for timezone handling in storage repository.

Tests cover scenarios where datetime values may be timezone-aware or naive
due to SQLite not preserving timezone info when storing datetimes.
"""

from datetime import UTC, datetime, timedelta

import pytest  # noqa: F401

from agentrx.config import AgentRXSettings, reset_settings
from agentrx.storage import Database, init_database, reset_database
from agentrx.storage.models import Run, RunStatus
from agentrx.storage.repository import Repository

# Constants for duration assertions (in seconds)
DURATION_30_MIN_MIN = 1700
DURATION_30_MIN_MAX = 1900
DURATION_45_MIN_MIN = 2600
DURATION_45_MIN_MAX = 2800
DURATION_45_MIN_EXPECTED = 2700
DURATION_45_MIN_TOLERANCE = 10
EXPECTED_STALE_COUNT = 3
DURATION_TOLERANCE_SMALL = 1


class TestStaleRunDetection:
    """Test stale run detection with various timezone scenarios."""

    def setup_method(self):
        reset_settings()

    def teardown_method(self):
        reset_database()
        reset_settings()

    def _create_settings(self, tmp_path):
        return AgentRXSettings(
            database_url=f"sqlite:///{tmp_path}/test.db",
            stale_session_timeout_minutes=30,
        )

    def _create_run_aware(
        self,
        db: Database,
        started_at: datetime,
        completed_at: datetime | None = None,
    ) -> Run:
        """Create a run with timezone-aware timestamps."""
        with db.session() as session:
            run = Run(
                base_url="https://example.com",
                started_at=started_at,
                completed_at=completed_at,
                status=RunStatus.RUNNING,
            )
            session.add(run)
            session.flush()
            return run

    def _create_run_naive(
        self,
        db: Database,
        started_at: datetime,
        completed_at: datetime | None = None,
    ) -> Run:
        """Create a run with naive (legacy) timestamps."""
        with db.session() as session:
            run = Run(
                base_url="https://example.com",
                started_at=started_at.replace(tzinfo=None) if started_at.tzinfo else started_at,
                completed_at=(
                    completed_at.replace(tzinfo=None)
                    if completed_at and completed_at.tzinfo
                    else completed_at
                ),
                status=RunStatus.RUNNING,
            )
            session.add(run)
            session.flush()
            return run

    def test_stale_route_detection_aware_timestamps(self, tmp_path):
        """Test stale run detection with timezone-aware timestamps."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create a run that started 60 minutes ago (should be stale with 30 min timeout)
        old_time = datetime.now(UTC) - timedelta(minutes=60)
        self._create_run_aware(db, old_time)

        repo = Repository(db)
        stale_runs = repo.get_stale_runs(timeout_minutes=30)

        assert len(stale_runs) == 1
        assert stale_runs[0].status == RunStatus.RUNNING

    def test_stale_run_detection_recent_not_stale(self, tmp_path):
        """Test that recent runs are not considered stale."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create a run that started 10 minutes ago (should NOT be stale with 30 min timeout)
        recent_time = datetime.now(UTC) - timedelta(minutes=10)
        self._create_run_aware(db, recent_time)

        repo = Repository(db)
        stale_runs = repo.get_stale_runs(timeout_minutes=30)

        assert len(stale_runs) == 0

    def test_stale_run_detection_naive_timestamps(self, tmp_path):
        """Test stale run detection with naive (legacy) timestamps."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create a run with naive timestamps that started 60 minutes ago
        old_time = datetime.now(UTC) - timedelta(minutes=60)
        self._create_run_naive(db, old_time)

        repo = Repository(db)
        stale_runs = repo.get_stale_runs(timeout_minutes=30)

        assert len(stale_runs) == 1
        assert stale_runs[0].status == RunStatus.RUNNING

    def test_stale_run_detection_mixed_timezones(self, tmp_path):
        """Test stale run detection with mixed naive/aware timestamps."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create one run with naive timestamp (old) and one with aware timestamp (recent)
        old_naive = datetime.now(UTC) - timedelta(minutes=60)
        recent_aware = datetime.now(UTC) - timedelta(minutes=10)

        self._create_run_naive(db, old_naive)
        self._create_run_aware(db, recent_aware)

        repo = Repository(db)
        stale_runs = repo.get_stale_runs(timeout_minutes=30)

        # Only the naive old run should be stale
        assert len(stale_runs) == 1
        assert stale_runs[0].started_at == old_naive.replace(tzinfo=None)

    def test_mark_run_interrupted_aware_timestamps(self, tmp_path):
        """Test mark_run_interrupted with timezone-aware timestamps."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        started_at = datetime.now(UTC) - timedelta(minutes=30)
        run = self._create_run_aware(db, started_at)

        repo = Repository(db)
        result = repo.mark_run_interrupted(run.id, "Session stale")

        assert result is not None
        assert result.status == RunStatus.INTERRUPTED
        assert result.error_message == "Interrupted: Session stale"
        assert result.completed_at is not None
        assert result.duration_seconds is not None
        assert result.duration_seconds > 0
        # Should be around 30 minutes = 1800 seconds
        assert DURATION_30_MIN_MIN < result.duration_seconds < DURATION_30_MIN_MAX

    def test_mark_run_interrupted_naive_timestamps(self, tmp_path):
        """Test mark_run_interrupted with naive (legacy) timestamps."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Start with a naive timestamp (legacy format)
        started_at = datetime.now(UTC) - timedelta(minutes=45)
        run = self._create_run_naive(db, started_at)

        repo = Repository(db)
        result = repo.mark_run_interrupted(run.id, "Session stale")

        assert result is not None
        assert result.status == RunStatus.INTERRUPTED
        assert result.duration_seconds is not None
        assert result.duration_seconds > 0
        # Should be around 45 minutes = 2700 seconds
        assert DURATION_45_MIN_MIN < result.duration_seconds < DURATION_45_MIN_MAX

    def test_mark_run_interrupted_missing_started_at(self, tmp_path):
        """Test mark_run_interrupted with missing started_at."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create a run with started_at=None (edge case)
        # Note: The model has nullable=False with default, so this will use default
        with db.session() as session:
            run = Run(
                base_url="https://example.com",
                started_at=None,
                status=RunStatus.RUNNING,
            )
            session.add(run)
            session.flush()

        repo = Repository(db)
        result = repo.mark_run_interrupted(run.id, "Session stale")

        assert result is not None
        assert result.status == RunStatus.INTERRUPTED
        # The model has nullable=False with default, so started_at will be set to default
        # Duration will be computed and very small (close to 0)
        assert result.duration_seconds is not None
        assert result.duration_seconds >= 0
        assert result.duration_seconds < DURATION_TOLERANCE_SMALL  # Should be very small

    def test_cleanup_stale_sessions_multiple(self, tmp_path):
        """Test cleanup_stale_sessions with multiple stale runs."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create 3 stale runs and 1 recent run
        old_time_1 = datetime.now(UTC) - timedelta(minutes=60)
        old_time_2 = datetime.now(UTC) - timedelta(minutes=120)
        old_time_3 = datetime.now(UTC) - timedelta(minutes=180)
        recent_time = datetime.now(UTC) - timedelta(minutes=10)

        self._create_run_aware(db, old_time_1)
        self._create_run_aware(db, old_time_2)
        self._create_run_aware(db, old_time_3)
        self._create_run_aware(db, recent_time)

        repo = Repository(db)
        count = repo.cleanup_stale_sessions(timeout_minutes=30)

        assert count == EXPECTED_STALE_COUNT

        # Verify all 3 stale runs are now interrupted
        stale_runs = repo.get_stale_runs(timeout_minutes=30)
        assert len(stale_runs) == 0

        # Verify the recent run is still running
        with db.session() as session:
            recent_run = session.query(Run).filter(Run.base_url == "https://example.com").all()
            running_runs = [r for r in recent_run if r.status == RunStatus.RUNNING]
            assert len(running_runs) == 1

    def test_repeated_cleanup_no_double_mark(self, tmp_path):
        """Test that repeated cleanup doesn't re-process already interrupted runs."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        old_time = datetime.now(UTC) - timedelta(minutes=60)
        self._create_run_aware(db, old_time)

        repo = Repository(db)

        # First cleanup
        count1 = repo.cleanup_stale_sessions(timeout_minutes=30)
        assert count1 == 1

        # Second cleanup - should find no stale runs
        count2 = repo.cleanup_stale_sessions(timeout_minutes=30)
        assert count2 == 0

        # Verify the run is still interrupted (not re-processed)
        with db.session() as session:
            run = session.query(Run).filter(Run.base_url == "https://example.com").first()
            assert run.status == RunStatus.INTERRUPTED
            assert run.error_message == "Interrupted: Session stale (no activity for 30 minutes)"

    def test_duration_calculation_accuracy(self, tmp_path):
        """Test that duration calculation is accurate."""
        settings = self._create_settings(tmp_path)
        reset_database()
        db = init_database(settings.database_url)

        # Create a run with exactly 45 minutes duration
        started_at = datetime.now(UTC) - timedelta(minutes=45)
        run = self._create_run_aware(db, started_at)

        repo = Repository(db)
        result = repo.mark_run_interrupted(run.id, "Session stale")

        assert result is not None
        assert result.duration_seconds is not None
        # Should be approximately 45 minutes (2700 seconds)
        assert (
            DURATION_45_MIN_EXPECTED - DURATION_45_MIN_TOLERANCE
            < result.duration_seconds
            < DURATION_45_MIN_EXPECTED + DURATION_45_MIN_TOLERANCE
        )
