# AI Knowledge Platform

企业知识库智能问答平台：把文档治理、RBAC 权限、RAG 检索问答和流式聊天工作台整合到一个可部署的系统中。浏览器只访问一个 `8080` 入口，后端按职责拆分为 `admin`、`chat`、`rag` 三个服务。

![登录页](docs/screenshots/01-login.png)

## 功能

- **统一认证与权限**：JWT 单点登录，`admin / editor / viewer` 三角色，接口级权限校验；匿名 401、越权 403、跨用户会话 404。
- **文档治理**：文档 CRUD、草稿/发布/下架、版本号、索引状态、单篇/全量重建；发布后自动同步 RAG 索引，失败可重试。
- **RAG 问答**：bge-m3 向量召回 ∪ 语料级 BM25，RRF 融合后精排；只检索已发布文档，回答带引用来源。
- **流式聊天**：SSE 输出 `sources → token → done`，支持普通聊天与知识库模式，多轮会话按用户隔离。
- **管理后台**：文档、用户、角色权限三个管理页，路由守卫与后端权限双重校验，适配移动端。
- **工程化交付**：PostgreSQL 双库 + Alembic、Redis 缓存、Docker Compose/Nginx、本地无 Docker 启动脚本、自动化测试与压测脚本。

## 架构

```text
Browser
  -> Nginx :8080
       /                                  web (Vue SPA)
       /api/auth|users|roles|permissions  admin :8200
       /api/documents                     admin :8200
       /api/conversations|chat|meta       chat  :8100
       /internal/*（仅内网）               rag   :8000
                                            -> Chroma
                                            -> Ollama (qwen + bge-m3)

admin -> PostgreSQL(platform_admin) + Redis
chat  -> PostgreSQL(platform_chat)
rag   -> Chroma 持久卷
```

`admin` 负责身份、权限和文档主数据；`chat` 负责会话与 SSE；`rag` 只做切片、检索和生成，不直接暴露给浏览器。文档发布时由 `admin` 调用 `rag` 的内部文档接口，切片 metadata 带 `document_id/version/status/category`，检索默认只保留 `status=published`。

## 界面

![文档管理](docs/screenshots/02-documents.png)

![知识库回答与引用](docs/screenshots/03-chat-citation.png)

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python 3.13、FastAPI、Pydantic v2、SQLAlchemy 2.0 |
| 数据 | PostgreSQL 16、Alembic、Redis 7、Chroma |
| 前端 | Vue 3、TypeScript、Vite、Pinia、Vue Router |
| RAG | Ollama、bge-m3、BM25 + 向量混合召回、RRF、混合精排 |
| 部署 | Docker Compose、Nginx、Uvicorn |
| 测试 | pytest、Vitest、Puppeteer |

## 快速开始

### Docker Compose

前置：Docker Desktop / Docker Engine，宿主机已运行 Ollama，并拉取 `qwen3.5:9b` 与 `bge-m3`。

```powershell
copy .env.example .env
# 修改 .env 中的 POSTGRES_PASSWORD、JWT_SECRET、RAG_SERVICE_TOKEN
docker compose up -d --build
# http://127.0.0.1:8080
```

Compose 会启动 PostgreSQL、Redis、admin、chat、rag、web、Nginx 七个服务，并在启动时执行 Alembic 迁移。

### 本地进程（无 Docker）

需要本机已有 PostgreSQL 与 Redis，并创建 `platform_admin`、`platform_chat` 两个库：

```powershell
copy .env.example .env
copy services\admin\.env.example services\admin\.env
copy services\chat\.env.example services\chat\.env
copy services\rag\.env.example services\rag\.env

# admin
cd services\admin
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --port 8200

# chat（新终端）
cd services\chat
python -m alembic upgrade head
uvicorn app.main:app --port 8100

# rag（新终端）
cd services\rag
uvicorn app.main:app --port 8000

# 首次索引（rag 已启动）
cd services\admin
python -m app.reindex

# 统一入口（新终端）
node scripts\gateway.mjs
# http://127.0.0.1:8080
```

开发热更新：`cd web; npm install; npm run dev`，浏览器访问 `:5173`，Vite 代理到三个后端。

## 演示账号

| 账号 | 密码 | 权限 |
|---|---|---|
| `admin` | `admin123` | 全部权限 |
| `editor` | `editor123` | 文档读写、聊天 |
| `viewer` | `viewer123` | 已发布文档只读、聊天 |

执行 `python -m app.demo_seed` 会幂等写入演示账号、30 篇种子文档，并重建 20 篇已发布文档的索引。

## 质量与性能

| 项目 | 结果 |
|---|---|
| admin / chat / rag 测试 | 39 / 16 / 32 passed |
| 前端组件测试 | 12 passed |
| 8080 浏览器 E2E | 30 / 30 passed |
| 跨服务集成检查 | 22 passed / 0 failed |
| 非 LLM 压测（20 并发 × 10 轮，800 请求） | 0 错误，P95 147 ms |
| SSE | 首 token 938 ms，完整回答 4162 ms |
| RAG 150 题评测 | 正确率 94.7%，引用 Hit@5 94.0% |

压测脚本：`scripts/load-test.mjs`；跨服务验收：`scripts/integration-test.mjs`；完整报告见 [`docs/reports/quality.md`](docs/reports/quality.md) 和 [`docs/reports/load-test.json`](docs/reports/load-test.json)。

```powershell
# 后端
cd services/admin; python -m pytest -q
cd services/chat;  python -m pytest -q
cd services/rag;   python -m pytest -q

# 前端
cd web; npm test -- --run

# 8080 全流程与压测（需服务已启动）
cd web; node scripts/e2e-full.mjs
cd ..; node scripts/integration-test.mjs
node scripts/load-test.mjs
```

## 目录

```text
services/
  admin/    认证、用户/角色/权限、文档主库、索引同步
  chat/     会话、消息、SSE、知识库模式代理
  rag/      切片、向量、混合召回、精排、引用
web/        Vue 3 工作台与管理后台
infra/      Nginx、PostgreSQL、Redis、Compose
scripts/    本地启动、网关、集成测试、压测
docs/       架构、API、演示、质量报告
```

## 文档

- [`docs/architecture.md`](docs/architecture.md)：架构、请求链路与安全边界
- [`docs/api.md`](docs/api.md)：跨服务 API 约定
- [`docs/demo.md`](docs/demo.md)：3 分钟演示脚本
- [`docs/release-v1.0.0.md`](docs/release-v1.0.0.md)：v1.0.0 发布说明
- [`docs/reports/quality.md`](docs/reports/quality.md)：测试、压测、评测与安全报告
- [`services/rag/eval/reports/eval_150.md`](services/rag/eval/reports/eval_150.md)：RAG 150 题逐题结果

## 已知限制

- Compose/Nginx 配置已提供，但当前交付环境使用本地 PostgreSQL + `scripts/gateway.mjs` 做等价验证，容器级 `up` 仍建议在 Docker 环境复核。
- Compose 依赖宿主机 Ollama，模型不打进镜像；首次启动需要等待模型加载。
- 文档同步目前是同步 HTTP + 状态重试，尚未升级为 outbox。
- 只做接口级 RBAC，不做行级 ACL；viewer 可以读取所有已发布文档。
- RAG 评测语料为 FastAPI 官方文档，平台种子文档用于演示，不代表评测语料质量。
