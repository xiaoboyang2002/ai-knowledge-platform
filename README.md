# ai-knowledge-platform

企业知识库智能问答平台：把 RAG 检索、AI 聊天工作台和 RBAC 治理合并成一个项目。

> 当前进度：P0（总仓迁移）+ P1（统一登录与会话隔离）实施中。P2 文档同步、P3 后台页面、P4 统一部署尚未开始。

## 结构

```text
services/
  admin/    用户、角色、权限、文档主库（原 rbac-admin）
  chat/     会话、SSE、知识库模式（原 ai-chat-app/backend）
  rag/      切片、向量、混合召回、精排、引用（原 rag-agent-kb）
web/        统一 Vue 工作台（原 ai-chat-app/frontend）
infra/      Nginx、Docker Compose
scripts/    本地启动、seed、评测
docs/       架构、API、演示
```

## 迁移来源

| 原仓库 | 迁入位置 | 来源 commit |
|---|---|---|
| `../rag-agent-kb` | `services/rag` | `9a8e9ab` |
| `../ai-chat-app/backend` | `services/chat` | `87b677d` |
| `../ai-chat-app/frontend` | `web` | `87b677d` |
| `../rbac-admin` | `services/admin` | `ec9858e` |

三个原仓库已打本地 tag `pre-integration`，原仓库不删除。详细说明见 `MIGRATION.md`。

## 本地启动

每个服务保留自己的依赖和 `.env`：

```powershell
# admin
cd services/admin
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
python -m app.seed
uvicorn app.main:app --port 8200

# chat
cd services/chat
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --port 8100

# rag
cd services/rag
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --port 8000

# web
cd web
npm install
npm run dev
```

或使用统一启动脚本（需要预先准备各服务的 Python）：

```powershell
$env:PYTHON_ADMIN = "E:\path\to\admin\.venv\Scripts\python.exe"
$env:PYTHON_CHAT  = "E:\path\to\chat\.venv\Scripts\python.exe"
$env:PYTHON_RAG   = "E:\path\to\rag\.venv\Scripts\python.exe"
.\scripts\dev.ps1 -Service all
```

## 统一认证约定

- `admin` 签发 JWT，claims 包含 `sub/username/roles/permissions/iss/aud/exp`。
- `chat` 用同一个 `JWT_SECRET` 校验，所有会话接口要求登录。
- `rag` 不直接对公网开放，只接受 `chat` 的 `X-Service-Token`。
- 浏览器最终只访问 Nginx `:8080`；开发期 Vite `:5173` 代理到各服务。

P1 完成后，`admin` 的 token 可以直接访问 `chat`；匿名访问返回 401。

## 文档

- `docs/architecture.md`：目标架构和请求链路
- `docs/api.md`：跨服务 API 约定（P1/P2 逐步补齐）
- `MIGRATION.md`：迁移来源和回滚方式
- `三项目整合计划.md`（上级目录）：完整 P0–P6 计划

## 已知限制

- 目前仍是三个独立服务，尚未加 Nginx 总入口。
- 文档主数据尚未同步到 RAG 索引（P2）。
- 后台管理页面尚未迁移到 Vue（P3）。
- 本机没有 Docker，Compose 将在 P4 补齐并验证。
