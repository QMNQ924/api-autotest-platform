from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import TestCase
from app.schemas.resources import Response
from app.services.resources import environment_by_id
from app.services.runner import run_case

router = APIRouter(prefix="/cases")
DB = Annotated[Session, Depends(get_db)]


class Assertion(BaseModel):
    type: Literal["status_code", "json_equals", "json_contains", "duration_lt"]
    path: str | None = Field(default=None, max_length=512)
    expected: JsonValue

    @model_validator(mode="after")
    def validate_rule(self):
        if self.type.startswith("json_") and not (self.path or "").strip():
            raise ValueError("请填写 JSONPath")
        if self.type == "status_code" and (
            type(self.expected) is not int or not 100 <= self.expected <= 599
        ):
            raise ValueError("请填写有效的状态码")
        if self.type == "duration_lt" and (
            type(self.expected) not in (float, int) or self.expected <= 0
        ):
            raise ValueError("耗时上限必须为正数")
        return self


class CaseInput(BaseModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD", "TRACE"]
    path: str = Field(max_length=2048, pattern=r"^/([^/].*)?$")
    headers: dict[str, str]
    query: dict[str, str]
    body: JsonValue
    assertions: list[Assertion]


class CaseDetail(CaseInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int


class RunInput(BaseModel):
    environment_id: int
    timeout: float = Field(default=10, gt=0, le=120)


class ResultView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    run_id: int
    status: str
    status_code: int | None
    duration_ms: int
    assertion_results: list[dict]
    response_snapshot: dict | None
    error: str | None


def case_by_id(db: Session, case_id: int) -> TestCase:
    case = db.get(TestCase, case_id)
    if case is None:
        raise HTTPException(404, "用例不存在")
    return case


@router.get("/{case_id}", response_model_exclude_unset=True)
def get_case(case_id: int, db: DB) -> Response[CaseDetail]:
    return Response[CaseDetail](data=case_by_id(db, case_id), message="ok")


@router.put("/{case_id}", response_model_exclude_unset=True)
def edit_case(case_id: int, payload: CaseInput, db: DB) -> Response[CaseDetail]:
    case = case_by_id(db, case_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(case, key, value)
    db.commit()
    return Response[CaseDetail](data=case, message="ok")


@router.post("/{case_id}/run")
def execute(case_id: int, payload: RunInput, db: DB) -> Response[ResultView]:
    case = case_by_id(db, case_id)
    env = environment_by_id(db, payload.environment_id)
    if case.project_id != env.project_id:
        raise HTTPException(404, "当前项目中不存在该环境")
    return Response[ResultView](data=run_case(db, case, env, payload.timeout))
