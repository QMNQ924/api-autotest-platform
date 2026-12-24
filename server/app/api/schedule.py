from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.runs import Summary, summary
from app.core.database import get_db
from app.models import Run, Schedule, TestCase
from app.schemas.resources import Response
from app.services import scheduler
from app.services.resources import environment_by_id, project_by_id

router = APIRouter(prefix="/projects/{project_id}/schedule")
DB = Annotated[Session, Depends(get_db)]


class ScheduleInput(BaseModel):
    enabled: bool
    frequency: Literal["hourly", "daily"]
    hour: int = Field(default=8, ge=0, le=23)
    minute: int = Field(ge=0, le=59)
    environment_id: int


class ScheduleView(BaseModel):
    enabled: bool = False
    frequency: str = "daily"
    hour: int = 8
    minute: int = 0
    environment_id: int | None = None
    next_run_at: datetime | None = None
    last_run: Summary | None = None


@router.get("")
def get_schedule(project_id: int, db: DB) -> Response[ScheduleView]:
    project_by_id(db, project_id)
    plan = db.get(Schedule, project_id)
    last = db.scalar(select(Run).where(
        Run.project_id == project_id, Run.trigger == "scheduled",
    ).order_by(Run.started_at.desc(), Run.id.desc()).limit(1))
    view = ScheduleView(last_run=summary(last) if last else None)
    if plan:
        view.environment_id = plan.environment_id
        view.frequency, view.hour, view.minute = plan.frequency, plan.hour, plan.minute
        if plan.next_run_at:
            view.enabled = True
            view.next_run_at = plan.next_run_at.replace(tzinfo=timezone.utc)
    return Response(data=view)


@router.put("")
def save_schedule(project_id: int, payload: ScheduleInput, db: DB) -> Response[ScheduleView]:
    project_by_id(db, project_id)
    if environment_by_id(db, payload.environment_id).project_id != project_id:
        raise HTTPException(404, "当前项目中不存在该环境")
    if payload.enabled and not db.scalar(select(TestCase.id).where(
        TestCase.project_id == project_id, TestCase.enabled.is_(True),
    ).limit(1)):
        raise HTTPException(422, "没有可运行的用例，请先导入接口")
    plan = db.get(Schedule, project_id) or Schedule(project_id=project_id)
    plan.environment_id = payload.environment_id
    plan.frequency = payload.frequency
    plan.hour, plan.minute = payload.hour, payload.minute
    plan.next_run_at = scheduler.next_run(plan, scheduler.utcnow()) if payload.enabled else None
    db.add(plan)
    db.commit()
    return get_schedule(project_id, db)
