import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core import database
from app.main import app

PROJECTS = "/api/projects"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    engine = database.make_engine(f"sqlite:///{tmp_path.as_posix()}/test.db")
    monkeypatch.setattr(database, "engine", engine)
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(app) as api:
        yield api
    engine.dispose()


@pytest.fixture()
def project(client):
    response = client.post(PROJECTS, json={"name": "本草行情接口"})
    assert response.status_code == 201
    return f"{PROJECTS}/{response.json()['data']['id']}"
