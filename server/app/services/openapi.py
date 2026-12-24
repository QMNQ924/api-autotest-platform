import hashlib
import json
import os
import re
from urllib.parse import quote

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ApiEndpoint, TestCase

MAX_SIZE = 5 * 1024 * 1024
METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
LOCAL_ORIGINS = "http://127.0.0.1:8001,http://localhost:8001"


def download(url: str) -> bytes:
    try:
        target = httpx.URL(url)
        allowed = os.getenv("OPENAPI_ALLOWED_ORIGINS", LOCAL_ORIGINS).split(",")
        origin = target.copy_with(raw_path=b"/", fragment=None)
        if (target.scheme not in ("http", "https") or target.userinfo or not target.host
                or not any(origin == httpx.URL(item.strip().rstrip("/") + "/") for item in allowed)):
            raise HTTPException(422, "请使用允许的 HTTP(S) 来源，或上传 JSON 文件")
        with httpx.Client(timeout=8, trust_env=False, follow_redirects=False) as client:
            with client.stream("GET", target, headers={"Accept-Encoding": "identity"}) as response:
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    if len(data) > MAX_SIZE:
                        raise HTTPException(413, "OpenAPI 文档不能超过 5 MiB")
                return bytes(data)
    except httpx.InvalidURL as exc:
        raise HTTPException(422, "OpenAPI URL 格式错误") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, "无法获取 OpenAPI 文档，请检查 URL 和服务状态") from exc


def require(valid: bool):
    if not valid:
        raise HTTPException(422, "无效的 OpenAPI 3.x 文档，请检查 paths、操作和参数定义")


def resolve(spec: dict, item: dict) -> dict:
    """Resolve local parameter and request body references without network I/O."""
    require(isinstance(item, dict))
    seen = set()
    while "$ref" in item:
        ref = item["$ref"]
        require(isinstance(ref, str) and ref.startswith("#/") and ref not in seen)
        seen.add(ref)
        item = spec
        for key in ref[2:].split("/"):
            item = item.get(key.replace("~1", "/").replace("~0", "~"))
            require(isinstance(item, dict))
    return item


def parameters(spec: dict, node: dict) -> dict:
    items = node.get("parameters", [])
    require(isinstance(items, list))
    result = {}
    for item in items:
        param = resolve(spec, item)
        name, location = param.get("name"), param.get("in")
        require(isinstance(name, str) and location in ("path", "query", "header", "cookie"))
        require(isinstance(param.get("schema", {}), dict))
        result[location, name] = param
    return result


def parse(raw: bytes) -> list[dict]:
    if len(raw) > MAX_SIZE:
        raise HTTPException(413, "OpenAPI 文档不能超过 5 MiB")
    try:
        spec = json.loads(raw)
        json.dumps(spec, allow_nan=False, ensure_ascii=False).encode()
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "JSON 格式错误，请上传有效的 JSON 文档") from exc
    require(isinstance(spec, dict) and bool(re.fullmatch(r"3\.\d+\.\d+.*", str(spec.get("openapi")))))
    paths = spec.get("paths")
    require(isinstance(paths, dict))
    endpoints = []
    for path, item in paths.items():
        if path.startswith("x-"):
            continue
        require(path.startswith("/") and len(path) <= 2048)
        item = resolve(spec, item)
        common = parameters(spec, item)
        for verb, op in item.items():
            if verb not in METHODS:
                continue
            require(isinstance(op, dict))
            summary = op.get("summary", "")
            operation_id = op.get("operationId", "")
            require(isinstance(summary, str) and isinstance(operation_id, str))
            params = common | parameters(spec, op)
            body = resolve(spec, op["requestBody"]) if "requestBody" in op else None
            endpoints.append(dict(
                path=path, method=verb.upper(), summary=summary, operation_id=operation_id,
                parameters=list(params.values()), request_body=body,
            ))
    if not endpoints:
        raise HTTPException(422, "OpenAPI 文档中没有可导入的接口")
    return endpoints


def path_example(param: dict):
    if "example" in param:
        return param["example"]
    examples = param.get("examples", {})
    if isinstance(examples, dict):
        for example in examples.values():
            if isinstance(example, dict) and "value" in example:
                return example["value"]
    schema = param.get("schema", {})
    values = schema.get("examples")
    if isinstance(values, list) and values:
        return values[0]
    return schema.get("example", schema.get("default"))


def default_case(endpoint: ApiEndpoint) -> TestCase:
    values = {}
    for param in endpoint.parameters:
        if param["in"] != "path":
            continue
        value = path_example(param)
        if isinstance(value, (str, int, float)) and value != "":
            text = value if isinstance(value, str) else json.dumps(value)
            values[param["name"]] = quote(text, safe="")
    path = re.sub(r"\{([^{}]+)\}", lambda m: values.get(m[1], m[0]), endpoint.path)
    require(len(path) <= 2048)
    name = endpoint.summary or endpoint.operation_id or f"{endpoint.method} {endpoint.path}"
    return TestCase(
        project_id=endpoint.project_id, name=name[:200], method=endpoint.method, path=path,
        assertions=[{"type": "status_code", "expected": 200}],
    )


def stage_endpoints(db: Session, project_id: int, raw: bytes, source: str) -> dict:
    operations = parse(raw)
    existing = {
        (item.method, item.path): item
        for item in db.scalars(select(ApiEndpoint).where(ApiEndpoint.project_id == project_id))
    }
    created = cases_created = 0
    for data in operations:
        endpoint = existing.get((data["method"], data["path"]))
        if endpoint is None:
            endpoint = ApiEndpoint(
                project_id=project_id, path_hash=hashlib.sha256(data["path"].encode()).hexdigest(),
            )
            db.add(endpoint)
            created += 1
        for key, value in data.items():
            setattr(endpoint, key, value)
        endpoint.source = source
        if endpoint.default_case_id is None:
            endpoint.default_case = default_case(endpoint)
            cases_created += 1
    return {"created": created, "updated": len(operations) - created, "cases_created": cases_created}


def import_endpoints(db: Session, project_id: int, raw: bytes, source: str) -> dict:
    try:
        result = stage_endpoints(db, project_id, raw, source)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "项目或接口已发生变化，请刷新后重试") from exc
    return result
