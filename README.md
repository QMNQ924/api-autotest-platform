# 接口自动化测试平台

> 导入 OpenAPI 文档，自动生成接口用例，跑回归，出报告，接 CI。

为春招简历打造的测试平台项目，演示靶子是自研的[本草行情](https://github.com/QMNQ924/herb-price-pipeline)真实接口。

## 快速启动

已支持项目和环境管理、OpenAPI 导入、接口搜索和用例列表。用例编辑、执行和报告仍在开发中。

### 本地开发

使用 Python 3.13 和 Node.js 22.12+。以下示例适用于 Windows PowerShell，两个终端均从仓库根目录开始。

首次安装依赖并初始化 SQLite，拉到新迁移后再执行一次 `alembic upgrade head`。

```powershell
python -m venv server/.venv
server/.venv/Scripts/python.exe -m pip install -r server/requirements-dev.txt
Push-Location server
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location
npm.cmd --prefix web ci
```

终端一启动后端

```powershell
cd server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

终端二启动前端

```powershell
npm.cmd --prefix web run dev
```

打开 [项目列表](http://localhost:5173/projects)，Vite 将 `/api` 转发到 `http://127.0.0.1:8000`。可直接访问 [健康检查](http://127.0.0.1:8000/api/health) 和 [接口文档](http://127.0.0.1:8000/docs)。

### 试用项目与环境

1. 新建项目「本草行情接口」，点击项目名进入环境管理。
2. 新建环境 `dev`，基础地址填 `http://127.0.0.1:8001/api/v1`，对应本草行情本地服务。
3. 添加请求头 `Accept` = `application/json` 和变量 `market` = `成都`。保存后刷新页面，点击编辑确认配置仍在。

当前仅保存环境配置，不会向目标地址发送请求。请求头和变量以 JSON 明文存储，请用演示值。删除项目会同时删除关联数据。

### 导入 OpenAPI

1. 在项目详情选择「接口 → 导入 OpenAPI」。本地启动本草行情服务后，输入 `http://127.0.0.1:8001/openapi.json`，也可以直接上传 OpenAPI 3.x JSON 文件（最大 5 MiB）。
2. 按方法、请求路径或摘要搜索接口。点击「查看用例」核对每个接口生成的用例，默认断言为状态码 200。路径参数优先使用示例值，缺省时保留 `{参数名}`。
3. 同一项目重复导入相同方法和路径会更新接口资料，保留原有用例。文档中消失的接口不会被自动删除。

URL 由后端直接读取，不跟随重定向。本地开发默认允许 `http://127.0.0.1:8001` 和 `http://localhost:8001`。Docker Compose 默认使用 `http://host.docker.internal:8001/openapi.json` 访问宿主机，需确保服务可从容器访问。其他来源请在启动后端或 Compose 前设置 `OPENAPI_ALLOWED_ORIGINS`，用逗号分隔完整来源（协议、主机和端口），此设置会替换默认值。

接口均位于 `/api/projects/{id}` 下。向 `POST /openapi-import` 提交 JSON `{"url":"http://127.0.0.1:8001/openapi.json"}` 或 multipart 字段 `file`。通过 `GET /endpoints` 和 `GET /cases` 查看导入结果。

### 测试与构建

```powershell
Push-Location server
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\alembic.exe check
Pop-Location
npm.cmd --prefix web run test
npm.cmd --prefix web run build
```

### 数据库与容器

- 本地默认使用 `server/platform.db`。如需 MySQL，先创建空库，再在迁移和启动后端的终端设置相同的 `DATABASE_URL`，格式为 `mysql+pymysql://USER:PASSWORD@HOST:3306/autotest?charset=utf8mb4`。
- 使用 Docker Compose 时，在仓库根目录运行 `docker compose up --build`。容器启动时自动执行迁移，默认 SQLite 数据保存在命名卷中。前端和后端分别占用 5173 和 8000 端口，启动前请先停止本地开发服务。

## 功能规划

- 项目与多环境管理（base_url、全局请求头、`{{变量}}` 替换）
- OpenAPI 导入自动生成接口与默认用例
- 用例编辑与断言（状态码 / JSONPath / 响应时间）
- 单条与批量运行、定时回归
- 测试报告：通过率、平均/P95 耗时、失败请求响应快照、历史趋势
- Mock 服务：一键把导入接口变成 Mock 端点

## 技术栈

Vue 3 + TypeScript + Vite + Element Plus + ECharts · FastAPI + SQLAlchemy + Alembic · Docker Compose · GitHub Actions

## 状态

🚧 开发中，一周计划见 [docs/ROADMAP.md](docs/ROADMAP.md)，任务拆解见 Issues。
