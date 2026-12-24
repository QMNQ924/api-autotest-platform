# 接口自动化测试平台 · 一周打磨计划

定位：给春招简历用的旗舰测试项目。一句话卖点——**导入 OpenAPI 文档，自动生成接口用例，跑回归，出报告，接 CI**。
演示靶子：本草行情的 FastAPI 接口（真实业务，不是玩具数据）。

## 技术栈（全部用你已熟的）

- 前端：Vue 3 + TypeScript + Vite + Element Plus + ECharts
- 后端：FastAPI + SQLAlchemy + Alembic + MySQL（或先 SQLite，部署再切 MySQL）
- 测试引擎：httpx + pytest 风格断言；报告自研（通过率、耗时分布、失败详情）
- 部署：Docker Compose；CI：GitHub Actions

## MVP 功能（本周只做这些，做完就是完整故事）

1. 项目与环境管理：多环境（dev/prod）base_url、全局请求头、变量 `{{token}}` 替换
2. OpenAPI 导入：粘贴 `/openapi.json` 地址或上传文件，自动生成接口列表与默认用例
3. 用例编辑：method、path、headers、query、body（JSON 编辑器）、断言（状态码 / JSONPath 等值 / 响应时间上限）
4. 运行：单条运行、按项目批量运行、并发数可调；结果落库
5. 报告：通过率、平均/P95 耗时、失败用例详情（请求/响应快照）、历史趋势图
6. 定时回归：cron 表达式定时跑，失败时页面红点 + 可选邮件通知
7. Mock 服务（加分）：一键把导入的接口变成 Mock 端点返回示例数据

## 一周排期（每天一个可演示增量）

- Day 1：仓库脚手架 + 数据模型（project/env/case/run/result）+ 项目/环境 CRUD 接口与页面
- Day 2：OpenAPI 解析器（后端）+ 导入生成用例 + 接口列表页
- Day 3：用例编辑器 + 单条运行 + 断言引擎（状态码/JSONPath/耗时）
- Day 4：批量运行 + 报告页（通过率、耗时分布、失败快照）+ 历史趋势
- Day 5：定时回归 + Mock 服务 + 拿本草行情 API 做完整演示数据
- Day 6：GitHub Actions CI（pytest + Vitest + Playwright）+ README（截图、架构图、快速启动）+ Docker 一键部署
- Day 7：录 1 分钟演示 GIF、写简历条目、补测试覆盖率徽章

## 简历写法（做完照填数字）

> 接口自动化测试平台（Vue 3 + FastAPI）：支持 OpenAPI 导入自动生成用例、多环境变量、JSONPath 断言、批量回归与定时任务，报告含通过率与 P95 耗时；以自研中药材行情平台的 X 个真实接口为靶子，回归用例 X 条，单次全量回归从手工 X 分钟降到 X 秒；GitHub Actions 持续集成，后端测试覆盖率 X%。

## 分工

- Muse：产品设计、Issue 拆解、代码评审、README 与简历文案、验收清单
- Codex（你电脑）：按 Issue 实施
- 你：每天跑一遍演示、拍板取舍、把项目讲成自己的故事（面试要能答“为什么这么设计”）
