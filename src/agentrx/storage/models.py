"""SQLAlchemy ORM models for AgentRTX."""

import enum
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""


class RunStatus(enum.StrEnum):
    """Status of a reconnaissance run."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


def generate_uuid() -> str:
    """Generate a UUID string."""
    return str(uuid.uuid4())


class Run(Base):
    """Reconnaissance run record."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    base_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[RunStatus] = mapped_column(
        Enum(RunStatus),
        default=RunStatus.RUNNING,
        nullable=False,
    )
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    config_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    pages: Mapped[list["Page"]] = relationship(
        "Page",
        back_populates="run",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_runs_started_at", "started_at"),
        Index("ix_runs_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Run(id={self.id[:8]}, url={self.base_url}, status={self.status})>"


class Page(Base):
    """Discovered page record."""

    __tablename__ = "pages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parent_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    screenshot_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    run: Mapped["Run"] = relationship("Run", back_populates="pages")
    elements: Mapped[list["Element"]] = relationship(
        "Element",
        back_populates="page",
        cascade="all, delete-orphan",
    )
    console_errors: Mapped[list["ConsoleError"]] = relationship(
        "ConsoleError",
        back_populates="page",
        cascade="all, delete-orphan",
    )
    failed_requests: Mapped[list["FailedRequest"]] = relationship(
        "FailedRequest",
        back_populates="page",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_pages_run_id", "run_id"),
        Index("ix_pages_url", "url"),
    )

    def __repr__(self) -> str:
        return f"<Page(id={self.id[:8]}, url={self.url}, depth={self.depth})>"


class Element(Base):
    """Interactive element record."""

    __tablename__ = "elements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    page_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    selector: Mapped[str] = mapped_column(String(512), nullable=False)
    tag: Mapped[str] = mapped_column(String(64), nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    attributes_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    page: Mapped["Page"] = relationship("Page", back_populates="elements")

    __table_args__ = (
        Index("ix_elements_page_id", "page_id"),
        Index("ix_elements_type", "type"),
    )

    def get_attributes(self) -> dict[str, str]:
        """Get attributes as dictionary."""
        if not self.attributes_json:
            return {}
        try:
            loaded = json.loads(self.attributes_json)
            if isinstance(loaded, dict):
                return {str(k): str(v) for k, v in loaded.items()}
        except json.JSONDecodeError:
            pass
        return {}

    def set_attributes(self, attrs: dict[str, str]) -> None:
        """Set attributes from dictionary."""
        self.attributes_json = json.dumps(attrs) if attrs else None

    def __repr__(self) -> str:
        return f"<Element(id={self.id[:8]}, tag={self.tag}, type={self.type})>"


class ConsoleError(Base):
    """Browser console error record."""

    __tablename__ = "console_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    page_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    error_type: Mapped[str] = mapped_column(String(64), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(String(512), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    page: Mapped["Page"] = relationship("Page", back_populates="console_errors")

    __table_args__ = (
        Index("ix_console_errors_page_id", "page_id"),
        Index("ix_console_errors_type", "error_type"),
    )

    def __repr__(self) -> str:
        return f"<ConsoleError(id={self.id[:8]}, type={self.error_type})>"


class FailedRequest(Base):
    """Failed network request record."""

    __tablename__ = "failed_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    page_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    page: Mapped["Page"] = relationship("Page", back_populates="failed_requests")

    __table_args__ = (
        Index("ix_failed_requests_page_id", "page_id"),
        Index("ix_failed_requests_status", "status_code"),
    )

    def __repr__(self) -> str:
        return f"<FailedRequest(id={self.id[:8]}, url={self.url}, status={self.status_code})>"
