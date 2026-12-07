# v1.0.0 发布说明

日期：2026-12-07

企业知识库智能问答平台首个可交付版本。一个仓库、一个 8080 入口，包含 RBAC 治理、文档主数据、RAG 检索问答、会话与引用跳转。

## 包含

- **统一登录与权限**：admin 签发 JWT，chat 校验；`admin/editor/viewer` 三角色；匿名 401、越权 403、跨用户会话 404。
- **文档治理**：文档 CRUD、草稿/发布/下架、版本号、索引状态、单篇/全量重建；发布后同步 RAG，失败可重试。
- **RAG 问答**：bge-m3 + Chroma，向量 ∪ BM25 混合召回 + 精排；只召回已发布文档；流式回答与引用来源。
- **统一工作台**：登录页、聊天页、文档管理、用户管理、角色权限、引用只读页；移动端适配。
- **部署**：PostgreSQL 双库 + Alembic；Redis 缓存；Docker Compose/Nginx 配置；无 Docker 时本地网关等价入口。
- **演示与交付**：`app.demo_seed`、3 分钟演示脚本、四张截图、架构/API/测试报告。

## 验收结果

| 项目 | 结果 |
|---|---|
| admin / chat / rag 测试 | 39 / 16 / 32 passed |
| 前端组件测试 | 12 passed |
| 8080 浏览器 E2E | 30 / 30 passed |
| 跨服务集成验收 | 22 passed / 0 failed |
| 非 LLM 压测（20×10，800 请求） | 0 错误，P95 147 ms |
| SSE | 首 token 938 ms，完整 4162 ms |
| RAG 150 题 | 正确率 94.7%，Hit@5 94.0%，与基线持平 |

## 启动

Docker：

```powershell
copy .env.example .env
# 修改 POSTGRES_PASSWORD / JWT_SECRET / RAG_SERVICE_TOKEN
docker compose up -d --build
docker compose exec admin python -m app.demo_seed
# http://127.0.0.1:8080
```

本地无 Docker：按 `README.md` 的“方式二”启动 PostgreSQL、Redis、admin、chat、rag，再执行 `python -m app.demo_seed` 和 `node scripts/gateway.mjs`。

演示账号：`admin/admin123`、`editor/editor123`、`viewer/viewer123`。

## 已知限制

- 本机没有 Docker，Compose/Nginx 未做容器级 `up`；本地用 PostgreSQL + 网关等价验证。
- 本机没有 JMeter/Java，压测使用等价 Node 脚本。
- 文档同步是同步 HTTP + 状态重试，不是 outbox。
- 只做接口级 RBAC，不做行级 ACL；viewer 可读所有已发布文档。
- 150 题评测使用原 `rag-agent-kb` 的 FastAPI 语料，不是平台 30 篇种子文档。

## 相关文档

- `README.md`：启动、测试与演示入口
- `docs/demo.md`：3 分钟演示脚本
- `docs/architecture.md`：架构与安全边界
- `docs/api.md`：跨服务 API
- `docs/reports/p5.md`：测试、评测与安全报告
- `docs/reports/p6.md`：演示与交付记录
