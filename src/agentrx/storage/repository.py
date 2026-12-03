"""Data access layer for AgentRTX."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func

from agentrx.config import get_settings

from .database import Database, get_database
from .models import ConsoleError, Element, FailedRequest, Page, Run, RunStatus


def _ensure_utc(dt: datetime | None) -> datetime | None:
    """Ensure a datetime is timezone-aware UTC.

    Naive datetimes are assumed to be UTC and get UTC timezone info attached.
    Already-aware datetimes are returned as-is.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class Repository:
    """Repository for database operations."""

    def __init__(self, db: Database | None = None):
        self.db = db or get_database()

    def create_run(self, base_url: str, config: dict[str, Any] | None = None) -> Run:
        """Create a new run record."""
        with self.db.session() as session:
            run = Run(
                base_url=base_url,
                config_json=json.dumps(config) if config else None,
                status=RunStatus.RUNNING,
            )
            session.add(run)
            session.flush()
            return run

    def complete_run(
        self,
        run_id: str,
        status: RunStatus,
        duration: float,
        error: str | None = None,
    ) -> Run | None:
        """Mark a run as completed."""
        with self.db.session() as session:
            run = session.get(Run, run_id)
            if run:
                run.completed_at = datetime.now(UTC)
                run.status = status
                run.duration_seconds = duration
                if error:
                    run.error_message = error
            return run

    def get_run(self, run_id: str) -> Run | None:
        """Get a run by ID."""
        with self.db.session() as session:
            return session.get(Run, run_id)

    def get_runs(self, limit: int = 10, offset: int = 0) -> list[Run]:
        """Get recent runs."""
        with self.db.session() as session:
            return (
                session.query(Run).order_by(Run.started_at.desc()).offset(offset).limit(limit).all()
            )

    def get_run_count(self) -> int:
        """Get total run count."""
        with self.db.session() as session:
            return session.query(func.count(Run.id)).scalar() or 0

    def create_page(  # noqa: PLR0913, PLR0917
        self,
        run_id: str,
        url: str,
        title: str | None,
        depth: int,
        parent_url: str | None,
        screenshot: str | None,
    ) -> Page:
        """Create a page record."""
        with self.db.session() as session:
            page = Page(
                run_id=run_id,
                url=url,
                title=title,
                depth=depth,
                parent_url=parent_url,
                screenshot_path=screenshot,
            )
            session.add(page)
            session.flush()
            return page

    def create_element(  # noqa: PLR0913, PLR0917
        self,
        page_id: str,
        selector: str,
        tag: str,
        type: str,
        text: str | None,
        attributes: dict[str, str] | None,
    ) -> Element:  # noqa: PLR0913, PLR0917
        """Create an element record."""
        with self.db.session() as session:
            element = Element(
                page_id=page_id,
                selector=selector,
                tag=tag,
                type=type,
                text=text,
                attributes_json=json.dumps(attributes) if attributes else None,
            )
            session.add(element)
            session.flush()
            return element

    def create_console_error(
        self,
        page_id: str,
        error_type: str,
        text: str,
        location: str | None,
    ) -> ConsoleError:
        """Create a console error record."""
        with self.db.session() as session:
            error = ConsoleError(
                page_id=page_id,
                error_type=error_type,
                text=text,
                location=location,
            )
            session.add(error)
            session.flush()
            return error

    def create_failed_request(
        self,
        page_id: str,
        url: str,
        method: str,
        status_code: int | None,
        error_text: str | None,
    ) -> FailedRequest:
        """Create a failed request record."""
        with self.db.session() as session:
            request = FailedRequest(
                page_id=page_id,
                url=url,
                method=method,
                status_code=status_code,
                error_text=error_text,
            )
            session.add(request)
            session.flush()
            return request

    def get_pages_for_run(self, run_id: str) -> list[Page]:
        """Get all pages for a run."""
        with self.db.session() as session:
            return (
                session.query(Page)
                .filter(Page.run_id == run_id)
                .order_by(Page.depth, Page.timestamp)
                .all()
            )

    def get_elements_for_page(self, page_id: str) -> list[Element]:
        """Get all elements for a page."""
        with self.db.session() as session:
            return session.query(Element).filter(Element.page_id == page_id).all()

    def get_errors_for_page(self, page_id: str) -> list[ConsoleError]:
        """Get all console errors for a page."""
        with self.db.session() as session:
            return session.query(ConsoleError).filter(ConsoleError.page_id == page_id).all()

    def get_failed_requests_for_page(self, page_id: str) -> list[FailedRequest]:
        """Get all failed requests for a page."""
        with self.db.session() as session:
            return session.query(FailedRequest).filter(FailedRequest.page_id == page_id).all()

    def get_run_with_details(self, run_id: str) -> Run | None:
        """Get a run with all related data loaded."""
        with self.db.session() as session:
            return session.get(Run, run_id)

    def get_stale_runs(self, timeout_minutes: int | None = None) -> list[Run]:
        """Get runs that have been in RUNNING state longer than the timeout.

        Fetches all RUNNING runs and filters in Python to safely handle
        timezone-aware vs naive datetime comparisons (SQLite may not preserve
        timezone info when storing datetimes).
        """
        settings = get_settings()
        timeout = timeout_minutes or settings.stale_session_timeout_minutes
        cutoff = datetime.now(UTC) - timedelta(minutes=timeout)

        with self.db.session() as session:
            all_running = session.query(Run).filter(Run.status == RunStatus.RUNNING).all()
            stale_runs: list[Run] = []
            for run in all_running:
                started_at = run.started_at
                if started_at is not None:
                    started_at_utc = _ensure_utc(started_at)
                    assert started_at_utc is not None
                    if started_at_utc < cutoff:
                        stale_runs.append(run)
            return stale_runs

    def mark_run_interrupted(self, run_id: str, reason: str) -> Run | None:
        """Mark a run as interrupted with a reason."""
        with self.db.session() as session:
            run = session.get(Run, run_id)
            if run and run.status == RunStatus.RUNNING:
                run.completed_at = datetime.now(UTC)
                run.status = RunStatus.INTERRUPTED
                run.error_message = f"Interrupted: {reason}"
                # Calculate duration if possible
                if run.started_at is not None:
                    started_at = _ensure_utc(run.started_at)
                    assert started_at is not None
                    run.duration_seconds = (run.completed_at - started_at).total_seconds()
            return run

    def cleanup_stale_sessions(self, timeout_minutes: int | None = None) -> int:
        """Detect and mark stale sessions as interrupted. Returns count of cleaned sessions."""
        stale_runs = self.get_stale_runs(timeout_minutes)
        count = 0
        for run in stale_runs:
            self.mark_run_interrupted(
                run.id,
                f"Session stale (no activity for {timeout_minutes or get_settings().stale_session_timeout_minutes} minutes)",
            )
            count += 1
        return count
