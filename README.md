# ai-knowledge-platform

企业知识库智能问答平台：把 RAG 检索、AI 聊天工作台和 RBAC 治理合并成一个项目。

> 当前进度：P0（总仓迁移）+ P1（统一登录与会话隔离）+ P2（文档主数据与 RAG 同步）+ P3（后台页面与引用跳转）已完成。P4 统一部署尚未开始。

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

### P1 已实现

- `admin` 签发平台 JWT，claims 带 `permissions`、`iss`、`aud`；`/api/auth/me` 同时返回权限。
- `chat` 校验 JWT 与 `chat:use`，按 `owner_id` 隔离会话；别人的会话返回 404。
- `rag` 内部接口只认 `X-Service-Token`，`/health` 保持公开。
- `web` 增加 `/login`、`/chat` 路由、auth store、请求自动带 `Authorization`、401 自动回登录页。
- 新增 `web/scripts/e2e-login.mjs`，覆盖未登录跳转、登录、刷新保持、退出清理。

### P1 验证

```powershell
# 后端
cd services/admin;  python -m pytest -q   # 27 passed
cd services/chat;   python -m pytest -q   # 15 passed
cd services/rag;    python -m pytest -q   # 25 passed

# 前端（先启动 admin/chat/rag 与 npm run dev）
cd web
npm run build
npm test -- --run                          # 11 passed
node scripts/e2e-login.mjs                 # 6/6 passed
```

本地联调时，`services/admin/.env` 与 `services/chat/.env` 必须使用同一个
`JWT_SECRET`，`services/chat/.env` 与 `services/rag/.env` 必须使用同一个
`RAG_SERVICE_TOKEN`。

### P2 已实现

- `admin` 文档增加 `version/index_status/indexed_at/index_error`；旧 SQLite 启动时自动补列。
- 新增发布、下架、单篇重建、全部重建接口；写操作提交数据库后再同步 RAG，RAG 不可用时文档仍保存并标记 `failed`。
- `rag` 新增 `PUT/DELETE /internal/documents/{id}`，按文本切片入库，不再依赖文件路径。
- 切片 metadata 带 `document_id/version/status/category/visibility`；向量召回和 BM25 默认过滤 `status=published`。
- 引用来源新增 `document_id/version/category`，聊天前端显示文档标题和编号。
- 种子文档共 30 篇，其中 20 篇已发布、10 篇草稿；执行 `python -m app.reindex` 重建已发布文档索引。

```powershell
# 先启动 rag，再在 admin 目录执行
cd services/admin
python -m app.reindex
```

`admin` 文档写接口：

```text
POST /api/documents/{id}/publish
POST /api/documents/{id}/unpublish
POST /api/documents/{id}/reindex
POST /api/documents/reindex
```

### P2 验证

- 草稿新建后检索不到；发布后可检索，引用带 `document_id`。
- 修改已发布文档，版本从 1 递增到 2，旧切片被替换，新内容可命中。
- 下架/删除后同一文档不再被召回。
- 停掉 RAG 后新建已发布文档仍返回 201，`index_status=failed`；恢复 RAG 后单篇重建成功。
- 当前测试：admin 33 passed，rag 31 passed。

### P3 已实现

- 前端路由拆为 `/login`、`/chat`、`/admin/*`、`/documents/:id`；后台使用嵌套的 `AdminLayout`。
- 文档管理页：搜索、状态/分类过滤、分页、新建、编辑、发布/下架、单篇/全部重建索引、删除，并展示索引状态和错误。
- 用户管理页：列表、搜索、新建、启停、分配角色、删除；当前登录账号禁止停用和删除。
- 角色管理页：角色卡片、权限分组勾选、新建、编辑、删除；`admin` 角色权限只读。
- 聊天页顶部改为用户菜单，显示角色徽标；管理员/编辑可见“管理后台”，viewer 不显示。
- 引用来源改为链接，点击打开 `/documents/:id` 只读文档页；有 `document:write` 权限时可跳回后台编辑。
- `/admin/*` 按 `permission` 做路由守卫；viewer 直接访问后台会回到 `/chat`，失联/过期 token 自动回登录页。
- 后台和聊天页均做移动端适配；后台侧栏在小屏变抽屉。
- `RAG_SYNC_TIMEOUT` 默认调整为 60 秒，避免 bge-m3 冷启动导致首次发布被误判失败；失败仍可在页面点“重建索引”恢复。

### P3 验证

```powershell
cd web
npm run build
npm test -- --run                 # 12 passed
node scripts/e2e-p3.mjs           # 30/30 passed
node scripts/e2e-login.mjs        # 8/8 passed
```

真实浏览器流程覆盖：admin 登录 → 刷新保持 → 后台移动端 → 建角色/权限勾选 → 建用户/editor/启停 → 建文档/编辑/发布/下架/重发 → 聊天知识库引用 → 打开只读文档页 → 删除文档/用户 → viewer 无管理入口和路由拦截 → 失效 token 回登录页。

## 文档

- `docs/architecture.md`：目标架构和请求链路
- `docs/api.md`：跨服务 API 约定（P1/P2 逐步补齐）
- `MIGRATION.md`：迁移来源和回滚方式
- `三项目整合计划.md`（上级目录）：完整 P0–P6 计划

## 已知限制

- 目前仍是三个独立服务，开发期由 Vite 代理；尚未加 Nginx 总入口。
- 生产 Nginx 的 `/api/auth`、`/api/users` 等 admin 路由随 P4 接入。
- 文档同步目前是同步调用 + 状态重试，尚未升级 outbox。
- 本机没有 Docker，Compose 将在 P4 补齐并验证。
