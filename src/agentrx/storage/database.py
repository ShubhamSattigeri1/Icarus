"""Database setup and session management for AgentRTX."""

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from agentrx.config import get_settings

from .models import Base

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine


class Database:
    """Database connection and session management."""

    def __init__(self, database_url: str | None = None):
        settings = get_settings()
        self.database_url = database_url or settings.database_url
        self.engine: Engine = create_engine(
            self.database_url,
            echo=False,
            pool_pre_ping=True,
            connect_args={"check_same_thread": False} if "sqlite" in self.database_url else {},
        )
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

        if "sqlite" in self.database_url:
            self._enable_sqlite_pragma()

    def _enable_sqlite_pragma(self) -> None:
        """Enable SQLite foreign keys and WAL mode."""

        @event.listens_for(self.engine, "connect")
        def set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    def create_tables(self) -> None:
        """Create all database tables."""
        Base.metadata.create_all(self.engine)

    def drop_tables(self) -> None:
        """Drop all database tables."""
        Base.metadata.drop_all(self.engine)

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations."""
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_session(self) -> Session:
        """Get a new session (caller must manage commit/rollback/close)."""
        return self.session_factory()


_database: Database | None = None


def get_database() -> Database:
    """Get the global database instance (singleton)."""
    global _database  # noqa: PLW0603
    if _database is None:
        _database = Database()
    return _database


def init_database(database_url: str | None = None) -> Database:
    """Initialize the global database instance."""
    global _database  # noqa: PLW0603
    _database = Database(database_url)
    _database.create_tables()
    return _database


def reset_database() -> None:
    """Reset the global database instance (for testing)."""
    global _database  # noqa: PLW0603
    _database = None
