import json
from datetime import timedelta
from threading import Barrier, Lock

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.models import Run, RunResult
from app.services import runner


@pytest.fixture
def options(client, project):
    env = client.post(project + "/environments", json={
        "name": "dev", "base_url": "http://127.0.0.1:8001",
    }).json()["data"]
    return {"environment_id": env["id"]}


def generate(client, project, count):
    paths = {f"/{i}": {"get": {"summary": f"行情 {i}"}} for i in range(1, count + 1)}
    spec = json.dumps({"openapi": "3.1.0", "paths": paths})
    result = client.post(project + "/openapi-import", files={"file": ("api.json", spec)})
    assert result.json()["data"]["cases_created"] == count
    return client.get(project + "/cases").json()["data"]


@pytest.mark.parametrize("limit", [None, 2])
def test_parallel_report_and_history(client, project, options, monkeypatch, limit):
    cases = generate(client, project, 20)
    other = client.post("/api/projects", json={"name": "other"}).json()["data"]
    other_path = f"/api/projects/{other['id']}"
    generate(client, other_path, 1)
    gate = Barrier(limit or 5, timeout=5)
    lock = Lock()
    active = peak = 0

    def send(case, env, timeout):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        if gate:
            gate.wait()
        with lock:
            active -= 1
        i = int(case.path[1:])
        reply = httpx.Response(404 if i == 20 else 200, json={"item": i})
        reply.elapsed = timedelta(milliseconds=i)
        return reply

    monkeypatch.setattr(runner, "send", send)
    if limit:
        options["concurrency"] = limit
    path = project + "/runs"
    response = client.post(path, json=options)
    assert response.status_code == 200
    assert peak == (limit or 5)
    report = response.json()["data"]
    assert report["trigger"] == "batch" and report["status"] == "failed"
    assert (report["total"], report["passed"], report["failed"]) == (20, 19, 1)
    assert (report["pass_rate"], report["avg_ms"], report["p95_ms"]) == (95, 10.5, 19)
    failure, = report["failures"]
    assert failure["case_id"] == cases[-1]["id"]
    assert failure["request_snapshot"] == {"method": "GET", "path": "/20", "name": "行情 20"}
    assert failure["assertion_results"][0]["actual"] == 404
    assert json.loads(failure["response_snapshot"]["body"]) == {"item": 20}
    with Session(database.engine) as db:
        assert db.scalar(select(Run)).trigger == "batch"
        assert [r.run_id for r in db.scalars(select(RunResult))] == [report["id"]] * 20

    gate = None
    single = client.post(f"/api/cases/{cases[0]['id']}/run", json=options).json()["data"]
    history = client.get(path).json()["data"]
    assert [row["trigger"] for row in history] == ["manual", "batch"]
    assert history[0]["id"] == single["run_id"] and history[0]["pass_rate"] == 100
    assert history[1]["duration_ms"] >= 0 and history[1]["started_at"].endswith("Z")
    assert "failures" not in history[1]
    assert client.get(f"{path}/{report['id']}").json()["data"] == report
    assert client.get(other_path + "/runs").json()["data"] == []
    assert client.get(f"{other_path}/runs/{report['id']}").status_code == 404
    assert client.post(other_path + "/runs", json=options).status_code == 404


def test_empty_invalid_and_partial_failure(client, project, options, monkeypatch):
    path = project + "/runs"
    assert client.post(path, json=options).status_code == 422
    generate(client, project, 2)
    for n in [0, 21]:
        assert client.post(path, json={**options, "concurrency": n}).status_code == 422
    assert client.get(path).json()["data"] == []

    def send(case, env, timeout):
        if case.path == "/1":
            raise httpx.ReadTimeout("timeout")
        reply = httpx.Response(200)
        reply.elapsed = timedelta(milliseconds=30)
        return reply

    monkeypatch.setattr(runner, "send", send)
    report = client.post(path, json=options).json()["data"]
    assert report["pass_rate"] == 50
    failure, = report["failures"]
    assert "超时" in failure["error"] and failure["response_snapshot"] is None
    assert report["p95_ms"] == max(30, failure["duration_ms"])
