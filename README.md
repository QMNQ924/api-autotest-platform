# 接口自动化测试平台

> 导入 OpenAPI 文档，自动生成接口用例，跑回归，出报告，接 CI。

为春招简历打造的测试平台项目，演示靶子是自研的[本草行情](https://github.com/QMNQ924/herb-price-pipeline)真实接口。

## 功能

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
