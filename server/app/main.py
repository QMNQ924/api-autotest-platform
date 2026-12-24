from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.cases import router as cases_router
from app.api.endpoints import router as endpoints_router
from app.api.resources import router
from app.api.runs import router as runs_router
from app.api.schedule import router as schedule_router
from app.schemas.resources import Response
from app.services.scheduler import lifespan

app = FastAPI(title="接口自动化测试平台", lifespan=lifespan)
app.include_router(router, prefix="/api")
app.include_router(endpoints_router, prefix="/api")
app.include_router(cases_router, prefix="/api")
app.include_router(runs_router, prefix="/api")
app.include_router(schedule_router, prefix="/api")


@app.get("/api/health")
def health() -> Response[dict[str, str]]:
    return Response(data={"status": "ok"})


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"data": None, "message": exc.detail}, exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    field = exc.errors()[0]["loc"][-1]
    message = {
        "name": "名称需为 1 至 100 个字符",
        "description": "描述不能超过 2000 个字符",
        "base_url": "请填写有效的 HTTP 或 HTTPS 地址",
    }.get(field, "请求参数格式有误")
    return JSONResponse({"data": None, "message": message}, 422)


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    return JSONResponse({"data": None, "message": "服务内部错误"}, 500)
