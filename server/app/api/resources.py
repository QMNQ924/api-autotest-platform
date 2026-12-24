from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models import Environment, Project
from app.schemas.resources import (
    EnvironmentInput, EnvironmentView, ProjectInput, ProjectView, Response,
)
from app.services.resources import environment_by_id, project_by_id, save

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]


@router.get("/projects")
def list_projects(db: DB) -> Response[list[ProjectView]]:
    query = select(Project).options(
        selectinload(Project.environments).load_only(Environment.name)
    ).order_by(Project.id.desc())
    return Response[list[ProjectView]](data=db.scalars(query).all())


@router.post("/projects", status_code=201)
def create_project(payload: ProjectInput, db: DB) -> Response[ProjectView]:
    project = Project(**payload.model_dump())
    save(db, project)
    return Response[ProjectView](data=project)


@router.get("/projects/{project_id}")
def get_project(project_id: int, db: DB) -> Response[ProjectView]:
    return Response[ProjectView](data=project_by_id(db, project_id))


@router.put("/projects/{project_id}")
def update_project(project_id: int, payload: ProjectInput, db: DB) -> Response[ProjectView]:
    project = project_by_id(db, project_id)
    project.name = payload.name
    project.description = payload.description
    save(db, project)
    return Response[ProjectView](data=project)


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: DB) -> Response[None]:
    db.delete(project_by_id(db, project_id))
    db.commit()
    return Response[None](data=None)


@router.get("/projects/{project_id}/environments")
def list_environments(project_id: int, db: DB) -> Response[list[EnvironmentView]]:
    return Response[list[EnvironmentView]](data=project_by_id(db, project_id).environments)


@router.post("/projects/{project_id}/environments", status_code=201)
def create_environment(
    project_id: int, payload: EnvironmentInput, db: DB
) -> Response[EnvironmentView]:
    project_by_id(db, project_id)
    environment = Environment(project_id=project_id, **payload.model_dump())
    save(db, environment)
    return Response[EnvironmentView](data=environment)


@router.put("/environments/{environment_id}")
def update_environment(
    environment_id: int, payload: EnvironmentInput, db: DB
) -> Response[EnvironmentView]:
    environment = environment_by_id(db, environment_id)
    for field, value in payload.model_dump().items():
        setattr(environment, field, value)
    save(db, environment)
    return Response[EnvironmentView](data=environment)


@router.delete("/environments/{environment_id}")
def delete_environment(environment_id: int, db: DB) -> Response[None]:
    db.delete(environment_by_id(db, environment_id))
    db.commit()
    return Response[None](data=None)
