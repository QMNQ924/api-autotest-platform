import json

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.models import Run, RunResult


@pytest.fixture
def sample(client, project, monkeypatch):
    monkeypatch.setenv("RUN_ALLOWED_ORIGINS", "http://127.0.0.1:8001")
    spec = {"openapi": "3.1.0", "paths": {"/prices": {"get": {"summary": "行情"}}}}
    client.post(project + "/openapi-import", files={"file": ("spec.json", json.dumps(spec))})
    case = client.get(project + "/cases").json()["data"][0]
    env = client.post(project + "/environments", json={
        "name": "dev", "base_url": "http://127.0.0.1:8001/api/",
        "headers": {"X-Id": "{{id}}", "Accept": "text/plain"},
        "variables": {"id": "8", "city": "成都"},
    }).json()["data"]
    return f"/api/cases/{case['id']}", {"environment_id": env["id"]}


def respond(monkeypatch, handler):
    def handle(_, req):
        reply = handler(req)
        return httpx.Response(reply.status_code, headers=reply.headers, stream=httpx.ByteStream(reply.content))

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)


def test_edit_and_run(client, sample, monkeypatch):
    path, options = sample
    case = client.get(path).json()["data"]
    case.update(
        method="POST", path="/prices/{{ id }}", headers={"accept": "application/json"},
        query={"market": "{{city}}"}, body={"ids": ["herb-{{id}}", 3, True]},
        assertions=[
            {"type": "status_code", "expected": 201},
            {"type": "json_equals", "path": "$.items[0].price", "expected": 9},
            {"type": "json_contains", "path": "$.name", "expected": "麦"},
            {"type": "duration_lt", "expected": 10000},
        ],
    )
    assert client.put(path, json=case).json()["data"] == case
    assert client.get(path).json()["data"] == case

    def send(req):
        assert req.method == "POST" and req.url.path == "/api/prices/8"
        assert req.headers["accept"] == "application/json" and req.headers["x-id"] == "8"
        assert req.url.params["market"] == "成都"
        assert json.loads(req.content) == {"ids": ["herb-8", 3, True]}
        assert req.extensions["timeout"]["read"] == 2.5
        return httpx.Response(201, json={"items": [{"price": 9}], "name": "麦冬", "pad": "x"*5000})

    respond(monkeypatch, send)
    result = client.post(path + "/run", json={**options, "timeout": 2.5}).json()["data"]
    assert result["status"] == "passed"
    assert [r["actual"] for r in result["assertion_results"]] == [201, 9, "麦冬", result["duration_ms"]]
    assert result["response_snapshot"]["truncated"]
    assert len(result["response_snapshot"]["body"]) <= 4096
    with Session(database.engine) as db:
        run = db.get(Run, result["run_id"])
        assert (run.total, run.passed, run.failed, run.status) == (1, 1, 0, "passed")
        assert run.started_at <= run.finished_at
        assert db.scalar(select(RunResult)).assertion_results == result["assertion_results"]


def test_wrong_expected_missing_and_invalid_jsonpath(client, sample, monkeypatch):
    path, options = sample
    case = client.get(path).json()["data"]
    case["assertions"] = [
        {"type": "status_code", "expected": 404},
        {"type": "json_equals", "path": "$.missing", "expected": None},
        {"type": "json_equals", "path": "$[", "expected": 1},
        {"type": "json_equals", "path": "$.id", "expected": True},
        {"type": "json_contains", "path": "$.list", "expected": "ok"},
    ]
    client.put(path, json=case)
    respond(monkeypatch, lambda req: httpx.Response(200, json={"id": 1, "list": ["ok"]}))
    result = client.post(path + "/run", json=options).json()["data"]
    assert result["status"] == "failed"
    details = result["assertion_results"]
    assert [r["passed"] for r in details] == [False, False, False, False, True]
    assert details[0]["actual"] == 200 and details[1]["error"] and details[2]["error"]


@pytest.mark.parametrize("exc,reason", [
    (httpx.ReadTimeout("timeout"), "超时"), (httpx.ConnectError("offline"), "连接"),
])
def test_network_failures_persist(client, sample, monkeypatch, exc, reason):
    path, options = sample

    def fail(req):
        assert req.extensions["timeout"]["connect"] == 10
        raise exc

    respond(monkeypatch, fail)
    result = client.post(path + "/run", json=options).json()["data"]
    assert reason in result["error"] and result["status_code"] is None
    with Session(database.engine) as db:
        run = db.scalar(select(Run))
        assert (run.status, run.failed, run.passed) == ("failed", 1, 0)
        assert db.scalar(select(RunResult)).error == result["error"]


def test_invalid_settings(client, sample, monkeypatch):
    path, options = sample
    respond(monkeypatch, lambda req: pytest.fail("unexpected request"))
    other = client.post("/api/projects", json={"name": "other"}).json()["data"]
    env = client.post(f"/api/projects/{other['id']}/environments", json={
        "name": "other", "base_url": "http://127.0.0.1:8001",
    }).json()["data"]
    assert client.post(path + "/run", json={"environment_id": env["id"]}).status_code == 404
    assert client.post(path + "/run", json={**options, "timeout": 0}).status_code == 422
    case = client.get(path).json()["data"]
    for changes in [{"path": "http://example.org"}, {"assertions": [{"type": "bad"}]}]:
        assert client.put(path, json={**case, **changes}).status_code == 422
    client.put(path, json={**case, "path": "/{{missing}}"})
    result = client.post(path + "/run", json=options).json()["data"]
    assert result["status"] == "failed" and "missing" in result["error"]


def test_duration_boundary_and_non_json():
    from app.services.runner import evaluate

    details = evaluate([
        {"type": "duration_lt", "expected": 5},
        {"type": "json_equals", "path": "$.a", "expected": None},
    ], httpx.Response(200, text="hello"), 5)
    assert details[0]["actual"] == 5 and not details[0]["passed"]
    assert not details[1]["passed"] and "JSON" in details[1]["error"]


def test_duration_excludes_client_setup(client, sample, monkeypatch):
    from datetime import timedelta

    path, options = sample
    reply = httpx.Response(200)
    reply.elapsed = timedelta(milliseconds=17)
    monkeypatch.setattr(httpx.Client, "request", lambda *args, **kwargs: reply)
    data = client.post(path + "/run", json=options).json()["data"]
    assert data["duration_ms"] == 17


def test_disallowed_origin_never_sends(client, sample, monkeypatch):
    path, options = sample
    monkeypatch.setenv("RUN_ALLOWED_ORIGINS", "https://example.org")
    respond(monkeypatch, lambda req: pytest.fail("unexpected request"))
    data = client.post(path + "/run", json=options).json()["data"]
    assert data["status"] == "failed" and "RUN_ALLOWED_ORIGINS" in data["error"]
