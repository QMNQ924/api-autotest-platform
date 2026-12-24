"""Create an isolated, public-read-only demo from the herb site's OpenAPI."""
import argparse
import json
import os

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models import ApiEndpoint, Environment, Project
from app.services.openapi import download, stage_endpoints

NAME = "本草行情"
PUBLIC = {
    "/api/v1/" + path for path in (
        "health", "herbs", "herbs/{herb_id}/filters", "prices/summary", "prices/trend",
        "prices", "anomalies", "exports/prices.xlsx", "exports/prices.csv", "predictions/status",
        "predictions/{series_id}", "prices/market-comparison", "rankings", "dashboard",
        "mining", "research", "profile/{series_id}",
    )
}
# 党参 · 安国药市 · 甘肃 · 中条
EXAMPLES = {"herb_id": "1", "series_id": "1", "origin_id": "1", "specification_id": "1"}


def configure(endpoint: ApiEndpoint, spec: dict) -> bool:
    case = endpoint.default_case
    path = endpoint.path
    op = spec["paths"][path].get(endpoint.method.lower(), {})
    protected = path.startswith("/api/v1/workspace") or op.get("security", spec.get("security"))
    case.path = path
    for key, value in {**EXAMPLES, "uid": "1"}.items():
        case.path = case.path.replace("{" + key + "}", value)
    required = {p["name"] for p in endpoint.parameters if p["in"] == "query" and p.get("required")}
    case.query = {key: EXAMPLES[key] for key in required if key in EXAMPLES}
    if protected:
        case.headers = {"Cookie": "herb_session={{demo_session}}"}
    if endpoint.method != "GET":
        reason = "非只读操作"
    elif protected:
        reason = "需鉴权"
    elif path not in PUBLIC:
        reason = "未确认公开"
    elif "{" in case.path or required - EXAMPLES.keys():
        reason = "缺少参数示例"
    else:
        return True
    case.enabled = False
    case.name = f"【跳过·{reason}】{case.name}"[:200]
    return False


def seed(db: Session, base_url: str, raw: bytes) -> int:
    with db.begin():
        if db.scalar(select(Project.id).where(Project.name == NAME)):
            raise ValueError("本草行情项目已存在，未覆盖任何数据")
        project = Project(name=NAME)
        db.add(project)
        db.flush()
        pid = project.id
        db.add(Environment(project_id=pid, name="演示", base_url=base_url,
                           headers={}, variables={"demo_session": ""}))
        result = stage_endpoints(db, pid, raw, "url")
        spec = json.loads(raw)
        endpoints = db.scalars(select(ApiEndpoint).where(ApiEndpoint.project_id == pid))
        count = sum(configure(endpoint, spec) for endpoint in endpoints)
        if not count:
            raise ValueError("文档中没有可演示的公开接口，已取消导入")
        skipped = result["created"] - count
        project.description = f"公开只读接口 {count} 条 · 默认跳过 {skipped} 条，原因见用例名称"
    return pid


def main():
    parser = argparse.ArgumentParser(description="一键导入本草行情演示项目")
    parser.add_argument("--base-url", default=os.getenv("HERB_BASE_URL", "http://127.0.0.1:8001"))
    base_url = parser.parse_args().base_url.rstrip("/")
    try:
        raw = download(base_url + "/openapi.json")
        with Session(engine) as db:
            pid = seed(db, base_url, raw)
            print(f"已创建「{NAME}」 /projects/{pid}  {db.get(Project, pid).description}")
    except (HTTPException, ValueError) as error:
        parser.error(error.detail if isinstance(error, HTTPException) else str(error))


if __name__ == "__main__":
    main()
