import json

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.models import TestCase as Case


@pytest.fixture()
def spec():
    return {
        "openapi": "3.1.0",
        "info": {"title": "行情", "version": "1.0"},
        "components": {"parameters": {"herb": {
            "name": "herb", "in": "path", "required": True, "schema": {"example": 8},
        }}},
        "paths": {"/prices/{herb}/{market}": {
            "parameters": [{"$ref": "#/components/parameters/herb"}],
            "get": {"operationId": "prices", "summary": "价格查询"},
            "post": {
                "parameters": [{"name": "herb", "in": "path", "example": "a/b"}],
                "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}},
            },
        }},
    }


def upload(client, project, spec):
    return client.post(f"{project}/openapi-import", files={
        "file": ("api.json", json.dumps(spec).encode(), "application/json"),
    })


def test_upload_and_generate_cases(client, project, spec):
    result = upload(client, project, spec)
    assert result.status_code == 200
    assert result.json()["data"] == {"created": 2, "updated": 0, "cases_created": 2}
    get, post = client.get(f"{project}/endpoints").json()["data"]
    assert (get["method"], get["operation_id"], get["summary"]) == ("GET", "prices", "价格查询")
    assert get["path"] == "/prices/{herb}/{market}"
    assert get["parameters"][0]["name"] == "herb"
    assert post["request_body"]["content"]["application/json"]["schema"]["type"] == "object"
    assert post["source"] == "file"
    cases = client.get(f"{project}/cases").json()["data"]
    assert [(c["method"], c["path"]) for c in cases] == [
        ("GET", "/prices/8/{market}"), ("POST", "/prices/a%2Fb/{market}"),
    ]
    assert all(c["assertions"] == [{"type": "status_code", "expected": 200}] for c in cases)


def test_reimport_preserves_edited_case_and_isolates_projects(client, project, spec):
    upload(client, project, spec)
    with Session(database.engine) as db:
        case = db.scalar(select(Case).where(Case.method == "GET"))
        case.name, case.path, case.assertions = "自定义", "/custom", []
        db.commit()
    spec["paths"]["/prices/{herb}/{market}"]["get"]["summary"] = "新摘要"
    assert upload(client, project, spec).json()["data"] == {
        "created": 0, "updated": 2, "cases_created": 0,
    }
    endpoints = client.get(f"{project}/endpoints").json()["data"]
    assert len(endpoints) == 2 and endpoints[0]["summary"] == "新摘要"
    first, second = client.get(f"{project}/cases").json()["data"]
    assert (first["name"], first["path"], first["assertions"]) == ("自定义", "/custom", [])
    other = client.post("/api/projects", json={"name": "其他"}).json()["data"]["id"]
    assert upload(client, f"/api/projects/{other}", spec).json()["data"]["created"] == 2
    assert client.delete(project).status_code == 200
    assert client.get(f"{project}/endpoints").status_code == 404
    assert len(client.get(f"/api/projects/{other}/cases").json()["data"]) == 2


def test_url_import_and_connection_error(client, project, spec, monkeypatch):
    monkeypatch.delenv("OPENAPI_ALLOWED_ORIGINS", raising=False)
    url = "http://127.0.0.1:8001/openapi.json"

    def respond(self, request, **kwargs):
        assert str(request.url) == url
        return httpx.Response(200, json=spec, request=request)

    monkeypatch.setattr(httpx.Client, "send", respond)
    path = f"{project}/openapi-import"
    assert client.post(path, json={"url": url}).json()["data"]["created"] == 2
    assert client.get(f"{project}/endpoints").json()["data"][0]["source"] == "url"

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.Client, "send", offline)
    response = client.post(path, json={"url": url})
    assert response.status_code == 502 and "无法获取" in response.json()["message"]


@pytest.mark.parametrize("raw, message", [
    (b"{", "JSON"), (b"{}", "OpenAPI"), (b'{"openapi":"2.0","paths":{}}', "OpenAPI"),
    (b'{"openapi":"3.0.3","paths":{"/ok":{"get":{}},"/bad":{"post":[]}}}', "OpenAPI"),
])
def test_invalid_document_is_atomic(client, project, raw, message):
    response = client.post(f"{project}/openapi-import", files={"file": ("bad.json", raw)})
    assert response.status_code == 422 and message in response.json()["message"]
    assert client.get(f"{project}/endpoints").json()["data"] == []
    assert client.get(f"{project}/cases").json()["data"] == []


@pytest.mark.parametrize("url", ["file:///tmp/spec", "http://user@127.0.0.1:8001/api", ""])
def test_invalid_url(client, project, url):
    assert client.post(f"{project}/openapi-import", json={"url": url}).status_code == 422


def test_configured_origin_and_size_limit(client, project, monkeypatch):
    monkeypatch.setenv("OPENAPI_ALLOWED_ORIGINS", "https://docs.example.com")
    path = f"{project}/openapi-import"
    assert client.post(path, json={"url": "http://localhost:8001/openapi.json"}).status_code == 422
    raw = b" " * (5 * 1024 * 1024 + 1)
    assert client.post(path, files={"file": ("large.json", raw)}).status_code == 413


def test_path_examples_and_zero_values(client, project, spec):
    spec["paths"] = {"/herbs/{id}/{market}": {"get": {"parameters": [
        {"in": "path", "name": "id", "schema": {"examples": [0, 1]}},
        {"in": "path", "name": "market", "examples": {"first": {"value": "a b"}}},
    ]}}}
    assert upload(client, project, spec).status_code == 200
    case, = client.get(f"{project}/cases").json()["data"]
    assert case["path"] == "/herbs/0/a%20b"
