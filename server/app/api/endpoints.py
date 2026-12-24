from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.database import get_db
from app.models import ApiEndpoint, TestCase
from app.schemas.resources import Response
from app.services.openapi import MAX_SIZE, download, import_endpoints
from app.services.resources import project_by_id

router = APIRouter(prefix="/projects/{project_id}")
DB = Annotated[Session, Depends(get_db)]


class EndpointView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    method: str
    path: str
    summary: str
    operation_id: str
    parameters: list
    request_body: dict | None
    source: str
    default_case_id: int | None


class CaseView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    method: str
    path: str
    assertions: list
    enabled: bool


async def read_source(request: Request) -> bytes | str:
    if request.headers.get("content-type", "").startswith("multipart/form-data"):
        async with request.form(max_files=1, max_fields=1) as form:
            file = form.get("file")
            if isinstance(file, UploadFile):
                return await file.read(MAX_SIZE + 1)
        raise HTTPException(422, "请选择一个 JSON 文件")
    try:
        data = await request.json()
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "请求 JSON 格式错误") from exc
    url = data.get("url") if isinstance(data, dict) else None
    if not isinstance(url, str) or not url.strip() or len(url) > 2048:
        raise HTTPException(422, "请提供有效的 OpenAPI URL")
    return url.strip()


@router.post("/openapi-import", openapi_extra={"requestBody": {
    "required": True,
    "content": {
        "application/json": {"schema": {
            "type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"],
        }},
        "multipart/form-data": {"schema": {
            "type": "object", "properties": {"file": {"type": "string", "format": "binary"}},
            "required": ["file"],
        }},
    },
}})
def import_document(
    project_id: int, db: DB, source: Annotated[bytes | str, Depends(read_source)],
) -> Response[dict[str, int]]:
    project_by_id(db, project_id)
    if isinstance(source, str):
        result = import_endpoints(db, project_id, download(source), "url")
    else:
        result = import_endpoints(db, project_id, source, "file")
    return Response(data=result)


@router.get("/endpoints")
def list_endpoints(project_id: int, db: DB) -> Response[list[EndpointView]]:
    project_by_id(db, project_id)
    query = select(ApiEndpoint).where(ApiEndpoint.project_id == project_id).order_by(ApiEndpoint.id)
    return Response[list[EndpointView]](data=db.scalars(query).all())


@router.get("/cases")
def list_cases(project_id: int, db: DB) -> Response[list[CaseView]]:
    project_by_id(db, project_id)
    query = select(TestCase).where(TestCase.project_id == project_id).order_by(
        TestCase.sort_order, TestCase.id
    )
    return Response[list[CaseView]](data=db.scalars(query).all())
