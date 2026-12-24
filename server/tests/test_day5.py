import json
from datetime import datetime, timedelta
from threading import Event

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import database
from app.models import Project
from app.services import runner


def test_migrate_old_runs_and_keep_results(tmp_path, monkeypatch):
    engine = database.make_engine(f"sqlite:///{tmp_path.as_posix()}/old.db")
    monkeypatch.setattr(database, "engine", engine)
    config = Config("alembic.ini")
    command.upgrade(config, "c891d65ef002")
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO project VALUES (1, 'demo', '', CURRENT_TIMESTAMP)"))
        conn.execute(text("""
            INSERT INTO run (id, project_id, `trigger`, status, total, passed, failed)
            VALUES (1, 1, 'schedule', 'passed', 1, 1, 0), (2, 1, 'batch', 'passed', 1, 1, 0)
        """))
        conn.execute(text("""
            INSERT INTO run_result (id, run_id, status, assertion_results)
            VALUES (1, 1, 'passed', '[]')
        """))
    for migrate, target, trigger in [(command.upgrade, "head", "scheduled"),
                                     (command.downgrade, "c891d65ef002", "schedule")]:
        migrate(config, target)
        with engine.connect() as conn:
            assert conn.scalars(text("SELECT `trigger` FROM run ORDER BY id")).all() == [trigger, "batch"]
            assert conn.scalar(text("SELECT run_id FROM run_result")) == 1
    engine.dispose()


@pytest.fixture
def plan(client, project):
    env = client.post(project + "/environments", json={
        "name": "dev", "base_url": "http://127.0.0.1:8001",
    }).json()["data"]
    spec = json.dumps({"openapi": "3.1.0", "paths": {"/check": {"get": {}}}})
    client.post(project + "/openapi-import", files={"file": ("api.json", spec)})
    return dict(enabled=True, frequency="daily", hour=8, minute=30, environment_id=env["id"])


def test_schedule_validation_and_deletion(client, project, plan):
    url = project + "/schedule"
    assert client.get(url).json()["data"]["enabled"] is False
    for changes in (dict(hour=24), dict(minute=-1), dict(frequency="weekly"), dict(environment_id=None)):
        assert client.put(url, json=plan | changes).status_code == 422
    other = client.post("/api/projects", json={"name": "other"}).json()["data"]["id"]
    assert client.put(f"/api/projects/{other}/schedule", json=plan).status_code == 404
    assert client.put(url, json=plan).status_code == 200
    assert client.put(url, json=plan | dict(enabled=False)).json()["data"]["next_run_at"] is None
    assert client.put(url, json=plan).status_code == 200
    client.delete(f"/api/environments/{plan['environment_id']}")
    assert client.get(url).json()["data"]["enabled"] is False


def test_schedule_clock_history_and_no_overlap(client, project, plan, monkeypatch):
    from app.services import scheduler

    url = project + "/schedule"
    now = datetime(2035, 12, 31, 0, 30)
    monkeypatch.setattr(scheduler, "utcnow", lambda: now)
    assert client.put(url, json=plan).json()["data"]["next_run_at"] == "2036-01-01T00:30:00Z"
    plan.update(frequency="hourly", minute=5)
    client.put(url, json=plan)
    assert client.get(url).json()["data"]["next_run_at"] == "2035-12-31T01:05:00Z"
    started, release = Event(), Event()
    calls = []

    def send(case, env, timeout):
        calls.append(case.path)
        started.set()
        assert release.wait(5)
        response = httpx.Response(200)
        response.elapsed = timedelta(milliseconds=7)
        return response

    monkeypatch.setattr(runner, "send", send)
    with scheduler.Scheduler() as jobs:
        jobs.tick(now)
        assert not started.is_set()
        due = datetime(2035, 12, 31, 1, 5)
        jobs.tick(due)
        try:
            assert started.wait(3)
            jobs.tick(due + timedelta(hours=1))
            assert client.get(url).json()["data"]["next_run_at"] == "2035-12-31T02:05:00Z"
        finally:
            release.set()
    assert calls == ["/check"]
    history = client.get(project + "/runs").json()["data"]
    assert len(history) == 1 and history[0]["trigger"] == "scheduled"
    assert history[0]["pass_rate"] == 100
    assert client.get(url).json()["data"]["last_run"] == history[0]


def test_seed_refuses_empty_demo_without_partial_project(client):
    from app.seed_demo import seed

    raw = b'{"openapi":"3.1.0","paths":{"/write":{"post":{}}}}'
    with Session(database.engine) as db:
        with pytest.raises(ValueError, match="没有可演示"):
            seed(db, "https://demo.example.org", raw)
        assert db.scalar(select(Project.id)) is None


def test_seed_public_only_and_preserve_existing(client, monkeypatch):
    from app.seed_demo import seed

    spec = {"openapi": "3.1.0", "paths": {
        "/api/v1/herbs/{herb_id}/filters": {"get": {}},
        "/api/v1/prices": {"get": {"parameters": [
            {"name": "series_id", "in": "query", "required": True},
        ]}},
        "/api/v1/workspace": {"get": {}},
        "/api/v1/workspace/users/{uid}": {"post": {}},
        "/api/v1/health": {"get": {"security": [{"auth": []}]}},
        "/api/v1/unknown": {"get": {}},
    }}
    raw = json.dumps(spec).encode()
    with Session(database.engine) as db:
        pid = seed(db, "https://demo.example.org", raw)
        with pytest.raises(ValueError, match="已存在"):
            seed(db, "https://demo.example.org", raw)
        assert len(db.scalars(select(Project)).all()) == 1
    project = f"/api/projects/{pid}"
    env, = client.get(project + "/environments").json()["data"]
    assert env["base_url"] == "https://demo.example.org"
    cases = client.get(project + "/cases").json()["data"]
    assert len(cases) == 6
    assert all("跳过" in case["name"] for case in cases if not case["enabled"])
    assert all("{" not in case["path"] for case in cases)
    auth = next(c for c in cases if c["path"] == "/api/v1/workspace")
    assert "{{" in client.get(f"/api/cases/{auth['id']}").json()["data"]["headers"]["Cookie"]
    requests = {}

    def send(case, env, timeout):
        requests[case.path] = case.query
        assert not case.headers
        response = httpx.Response(200)
        response.elapsed = timedelta(milliseconds=10)
        return response

    monkeypatch.setattr(runner, "send", send)
    result = client.post(project + "/runs", json={"environment_id": env["id"]}).json()["data"]
    assert result["passed"] == result["total"] == 2
    assert requests == {"/api/v1/herbs/1/filters": {}, "/api/v1/prices": {"series_id": "1"}}
