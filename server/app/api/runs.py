from datetime import datetime, timezone
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.cases import ResultView, RunInput
from app.core.database import get_db
from app.models import Run, RunResult, TestCase
from app.schemas.resources import Response
from app.services.resources import environment_by_id, project_by_id
from app.services.runner import run_batch

router = APIRouter(prefix="/projects/{project_id}/runs")
DB = Annotated[Session, Depends(get_db)]


class BatchInput(RunInput):
    concurrency: int = Field(default=5, ge=1, le=20)


class Summary(BaseModel):
    id: int
    project_id: int
    environment_id: int | None
    trigger: str
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    total: int
    passed: int
    failed: int
    pass_rate: float
    duration_ms: int | None


class Failure(ResultView):
    case_id: int | None
    request_snapshot: dict | None


class Report(Summary):
    avg_ms: float
    p95_ms: int
    failures: list[Failure]


def summary(run: Run) -> Summary:
    elapsed = None
    if run.started_at and run.finished_at:
        elapsed = round((run.finished_at - run.started_at).total_seconds() * 1000)
    return Summary(
        id=run.id, project_id=run.project_id, environment_id=run.environment_id,
        trigger=run.trigger, status=run.status, total=run.total, passed=run.passed,
        failed=run.failed, pass_rate=round(100 * run.passed / run.total, 2) if run.total else 0,
        started_at=run.started_at.replace(tzinfo=timezone.utc) if run.started_at else None,
        finished_at=run.finished_at.replace(tzinfo=timezone.utc) if run.finished_at else None,
        duration_ms=elapsed,
    )


def report(db: Session, run: Run) -> Report:
    durations = db.scalars(select(RunResult.duration_ms).where(
        RunResult.run_id == run.id, RunResult.duration_ms.is_not(None)
    ).order_by(RunResult.duration_ms)).all()
    failures = db.scalars(select(RunResult).where(
        RunResult.run_id == run.id, RunResult.status == "failed"
    ).order_by(RunResult.id)).all()
    count = len(durations)
    return Report(
        **summary(run).model_dump(), failures=failures,
        avg_ms=round(sum(durations) / count, 2) if count else 0,
        p95_ms=durations[ceil(0.95 * count) - 1] if count else 0,
    )


@router.post("")
def execute_batch(project_id: int, payload: BatchInput, db: DB) -> Response[Report]:
    project_by_id(db, project_id)
    env = environment_by_id(db, payload.environment_id)
    if env.project_id != project_id:
        raise HTTPException(404, "当前项目中不存在该环境")
    cases = db.scalars(select(TestCase).where(
        TestCase.project_id == project_id, TestCase.enabled.is_(True),
    ).order_by(TestCase.sort_order, TestCase.id)).all()
    if not cases:
        raise HTTPException(422, "没有可运行的用例，请先导入接口")
    run = run_batch(db, list(cases), env, payload.timeout, payload.concurrency)
    return Response(data=report(db, run))


@router.get("")
def history(project_id: int, db: DB) -> Response[list[Summary]]:
    project_by_id(db, project_id)
    runs = db.scalars(select(Run).where(Run.project_id == project_id)
                      .order_by(Run.started_at.desc(), Run.id.desc()))
    return Response(data=[summary(run) for run in runs])


@router.get("/{run_id}")
def get_report(project_id: int, run_id: int, db: DB) -> Response[Report]:
    run = db.get(Run, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(404, "运行记录不存在")
    return Response(data=report(db, run))
