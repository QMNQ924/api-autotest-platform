from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Project(Base):
    __tablename__ = "project"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    environments: Mapped[list["Environment"]] = relationship(
        order_by="Environment.id", passive_deletes="all"
    )

    @property
    def environment_names(self) -> list[str]:
        return [env.name for env in self.environments]


class Environment(Base):
    __tablename__ = "environment"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str] = mapped_column(String(2048))
    headers: Mapped[dict] = mapped_column(JSON, default=dict)
    variables: Mapped[dict] = mapped_column(JSON, default=dict)


class Schedule(Base):
    __tablename__ = "schedule"

    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), primary_key=True)
    environment_id: Mapped[int] = mapped_column(ForeignKey("environment.id", ondelete="CASCADE"))
    frequency: Mapped[str] = mapped_column(String(10))
    hour: Mapped[int]
    minute: Mapped[int]
    next_run_at: Mapped[datetime | None] = mapped_column(index=True)


class TestCase(Base):
    __tablename__ = "test_case"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    method: Mapped[str] = mapped_column(String(16))
    path: Mapped[str] = mapped_column(String(2048))
    headers: Mapped[dict] = mapped_column(JSON, default=dict)
    query: Mapped[dict] = mapped_column(JSON, default=dict)
    body: Mapped[Any | None] = mapped_column(JSON)
    assertions: Mapped[list] = mapped_column(JSON, default=list)
    sort_order: Mapped[int] = mapped_column(default=0)
    enabled: Mapped[bool] = mapped_column(default=True)


class ApiEndpoint(Base):
    __tablename__ = "api_endpoint"
    # Keep the composite index within MySQL's utf8mb4 key length limit.
    __table_args__ = (UniqueConstraint("project_id", "method", "path_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    method: Mapped[str] = mapped_column(String(16))
    path: Mapped[str] = mapped_column(String(2048))
    path_hash: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(Text)
    operation_id: Mapped[str] = mapped_column(Text)
    parameters: Mapped[list] = mapped_column(JSON)
    request_body: Mapped[dict | None] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(16))
    default_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_case.id", ondelete="SET NULL"), unique=True
    )
    default_case: Mapped[TestCase | None] = relationship()


class Run(Base):
    __tablename__ = "run"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    environment_id: Mapped[int | None] = mapped_column(ForeignKey("environment.id", ondelete="SET NULL"))
    # SQLite has no length constraint. Keep its existing column and dependent results intact.
    trigger: Mapped[str] = mapped_column(
        Enum("manual", "scheduled", "ci", "batch", name="run_trigger").with_variant(String(), "sqlite")
    )
    status: Mapped[str] = mapped_column(String(32))
    total: Mapped[int] = mapped_column(default=0)
    passed: Mapped[int] = mapped_column(default=0)
    failed: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class RunResult(Base):
    __tablename__ = "run_result"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id", ondelete="CASCADE"), index=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("test_case.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(32))
    status_code: Mapped[int | None]
    duration_ms: Mapped[int | None]
    request_snapshot: Mapped[dict | None] = mapped_column(JSON)
    response_snapshot: Mapped[dict | None] = mapped_column(JSON)
    assertion_results: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text)
