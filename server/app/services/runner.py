import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import partial
from time import perf_counter

import httpx
from jsonpath_ng import parse
from jsonpath_ng.exceptions import JSONPathError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Environment, Run, RunResult, TestCase
from app.services.openapi import LOCAL_ORIGINS

PREVIEW_LIMIT = 4096
VARIABLE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


def substitute(value, variables: dict[str, str]):
    def replace(match):
        name = match[1]
        if name not in variables:
            raise ValueError(f"未定义环境变量：{name}")
        return variables[name]

    if isinstance(value, str):
        return VARIABLE.sub(replace, value)
    if isinstance(value, dict):
        return {key: substitute(item, variables) for key, item in value.items()}
    if isinstance(value, list):
        return [substitute(item, variables) for item in value]
    return value


def send(case: TestCase, env: Environment, timeout: float) -> httpx.Response:
    base = httpx.URL(env.base_url)
    allowed = os.getenv("RUN_ALLOWED_ORIGINS", LOCAL_ORIGINS).split(",")
    origin = base.copy_with(raw_path=b"/", fragment=None)
    if (base.scheme not in ("http", "https") or base.userinfo or base.query or base.fragment
            or not any(origin == httpx.URL(item.strip().rstrip("/") + "/") for item in allowed)):
        raise ValueError("请检查环境基础地址及 RUN_ALLOWED_ORIGINS 允许的来源")
    path = substitute(case.path, env.variables)
    if "{" in path or "}" in path:
        raise ValueError("请先填写路径参数")
    url = str(base).rstrip("/") + path
    headers = httpx.Headers(substitute(env.headers, env.variables))
    headers.update(substitute(case.headers, env.variables))
    with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as client:
        return client.request(
            case.method, url, headers=headers, params=substitute(case.query, env.variables) or None,
            json=substitute(case.body, env.variables),
        )


def equal(actual, expected):
    # JSON booleans are distinct from numbers, even though True == 1 in Python.
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    return actual == expected


def contains(actual, expected):
    if isinstance(actual, list):
        return any(equal(item, expected) for item in actual)
    return isinstance(actual, (str, dict)) and isinstance(expected, str) and expected in actual


def evaluate(rules: list[dict], response: httpx.Response, duration: int) -> list[dict]:
    results = []
    document, json_error = None, None
    if any(rule["type"].startswith("json_") for rule in rules):
        try:
            document = response.json()
        except (ValueError, RecursionError):
            json_error = "响应不是有效 JSON"
    for rule in rules:
        kind, expected = rule["type"], rule["expected"]
        detail = {**rule, "passed": False, "actual": None}
        results.append(detail)
        if kind == "status_code":
            detail.update(actual=response.status_code, passed=response.status_code == expected)
        elif kind == "duration_lt":
            detail.update(actual=duration, passed=duration < expected)
        else:
            if json_error:
                detail["error"] = json_error
                continue
            try:
                matches = [match.value for match in parse(rule["path"]).find(document)]
            except (JSONPathError, ValueError, TypeError, IndexError, KeyError, RecursionError):
                detail["error"] = "JSONPath 表达式无效"
                continue
            if not matches:
                detail["error"] = "JSONPath 未匹配到值"
                continue
            actual = matches[0] if len(matches) == 1 else matches
            check = equal if kind == "json_equals" else contains
            detail.update(actual=actual, passed=check(actual, expected))
    return results


def execute_case(case: TestCase, env: Environment, timeout: float) -> RunResult:
    result = RunResult(case_id=case.id, assertion_results=[],
                       request_snapshot={"method": case.method, "path": case.path, "name": case.name})
    start = perf_counter()
    try:
        response = send(case, env, timeout)
    except httpx.TimeoutException:
        result.error = f"请求超时（{timeout:g} 秒）"
    except httpx.ConnectError:
        result.error = "无法连接目标服务，请检查环境地址与服务状态"
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError):
        result.error = "请求失败，请检查目标地址、请求头和响应格式"
    except ValueError as exc:
        result.error = f"请求失败：{exc}"
    if result.error:
        result.duration_ms = round((perf_counter() - start) * 1000)
    else:
        result.duration_ms = round(response.elapsed.total_seconds() * 1000)
        result.status_code = response.status_code
        result.response_snapshot = {
            "body": response.text[:PREVIEW_LIMIT], "truncated": len(response.text) > PREVIEW_LIMIT,
        }
        result.assertion_results = evaluate(case.assertions, response, result.duration_ms)
    passed = not result.error and all(item["passed"] for item in result.assertion_results)
    result.status = "passed" if passed else "failed"
    return result


def save_run(db: Session, run: Run, results: list[RunResult]) -> None:
    run.total = len(results)
    run.passed = sum(result.status == "passed" for result in results)
    run.failed = run.total - run.passed
    run.status = "failed" if run.failed else "passed"
    run.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(run)
    db.flush()
    for result in results:
        result.run_id = run.id
    db.add_all(results)
    db.commit()


def run_case(db: Session, case: TestCase, env: Environment, timeout: float) -> RunResult:
    run = Run(project_id=case.project_id, environment_id=env.id, trigger="manual",
              started_at=datetime.now(timezone.utc).replace(tzinfo=None))
    result = execute_case(case, env, timeout)
    save_run(db, run, [result])
    return result


def enabled_cases(db: Session, project_id: int) -> list[TestCase]:
    return list(db.scalars(select(TestCase).where(
        TestCase.project_id == project_id, TestCase.enabled.is_(True),
    ).order_by(TestCase.sort_order, TestCase.id)))


def run_batch(db: Session, cases: list[TestCase], env: Environment, timeout: float,
              concurrency: int, *, trigger: str = "batch") -> Run:
    # Detach the loaded inputs and release the connection before waiting on HTTP.
    db.expunge(env)
    for case in cases:
        db.expunge(case)
    db.rollback()
    run = Run(project_id=env.project_id, environment_id=env.id, trigger=trigger,
              started_at=datetime.now(timezone.utc).replace(tzinfo=None))
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(partial(execute_case, env=env, timeout=timeout), cases))
    save_run(db, run, results)
    return run
