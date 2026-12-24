import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core import database
from app.main import app

PROJECTS = "/api/projects"
ENV = {
    "name": "dev",
    "base_url": "http://127.0.0.1:8001/api/v1",
    "headers": {"Accept": "application/json"},
    "variables": {"market": "成都"},
}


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


@pytest.fixture()
def environment(client, project):
    response = client.post(f"{project}/environments", json=ENV)
    assert response.status_code == 201
    return f"/api/environments/{response.json()['data']['id']}"


def test_health_and_migration(client):
    assert client.get("/api/health").json() == {"data": {"status": "ok"}, "message": "ok"}
    assert set(inspect(database.engine).get_table_names()) == {
        "alembic_version", "project", "environment", "test_case", "run", "run_result"
    }


def test_project_detail_and_list(client, project):
    detail = client.get(project).json()["data"]
    assert detail["name"] == "本草行情接口"
    assert detail["environment_names"] == []
    assert detail["created_at"].endswith("Z")
    assert client.get(PROJECTS).json()["data"] == [detail]


def test_update_project(client, project):
    payload = {"name": " 行情 ", "description": "更新描述"}
    assert client.put(project, json=payload).status_code == 200
    detail = client.get(project).json()["data"]
    assert detail["name"] == "行情"
    assert detail["description"] == "更新描述"


def test_duplicate_project(client, project):
    result = client.post(PROJECTS, json={"name": "本草行情接口"})
    assert result.status_code == 409
    assert result.json()["data"] is None


@pytest.mark.parametrize("name", [" ", "a" * 101])
def test_invalid_name(client, name):
    assert client.post(PROJECTS, json={"name": name}).status_code == 422


def test_delete_project_cascades(client, project, environment):
    assert client.delete(project).status_code == 200
    assert client.get(project).status_code == 404
    assert client.delete(environment).status_code == 404
    assert client.get(PROJECTS).json()["data"] == []


def test_environment_roundtrip(client, project, environment):
    item, = client.get(f"{project}/environments").json()["data"]
    assert {key: item[key] for key in ENV} == ENV
    summary = client.get(PROJECTS).json()["data"][0]
    assert summary["environment_names"] == ["dev"]
    assert "headers" not in summary


def test_update_environment(client, project, environment):
    updated = {**ENV, "name": "stage", "headers": {}, "variables": {"region": "西南"}}
    assert client.put(environment, json=updated).status_code == 200
    item, = client.get(f"{project}/environments").json()["data"]
    assert {key: item[key] for key in updated} == updated


def test_delete_environment(client, project, environment):
    assert client.delete(environment).status_code == 200
    assert client.get(f"{project}/environments").json()["data"] == []
    assert client.delete(environment).status_code == 404


def test_environment_scoped_by_project(client, project, environment):
    assert client.post(f"{project}/environments", json=ENV).status_code == 409
    other = client.post(PROJECTS, json={"name": "另一项目"}).json()["data"]["id"]
    url = f"{PROJECTS}/{other}/environments"
    assert client.get(url).json()["data"] == []
    assert client.post(url, json=ENV).status_code == 201


def test_no_orphan_environment(client):
    url = f"{PROJECTS}/999/environments"
    assert client.get(url).status_code == 404
    assert client.post(url, json=ENV).status_code == 404


@pytest.mark.parametrize("invalid", [
    {"base_url": "file:///tmp"},
    {"headers": {"": "x"}},
    {"headers": {"Accept": "json", "accept": "text"}},
])
def test_invalid_environment(client, project, invalid):
    result = client.post(f"{project}/environments", json={**ENV, **invalid})
    assert result.status_code == 422
    assert result.json()["message"]
