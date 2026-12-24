from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Environment, Project


def project_by_id(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "项目不存在")
    return project


def environment_by_id(db: Session, environment_id: int) -> Environment:
    environment = db.get(Environment, environment_id)
    if environment is None:
        raise HTTPException(404, "环境不存在")
    return environment


def save(db: Session, entity: Project | Environment):
    db.add(entity)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        message = "项目名称已存在" if isinstance(entity, Project) else "该项目中已有同名环境"
        raise HTTPException(409, message) from exc
    db.refresh(entity)
