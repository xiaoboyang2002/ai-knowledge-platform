# ai-knowledge-platform

企业知识库智能问答平台：把 RAG 检索、AI 聊天工作台和 RBAC 治理合并成一个项目。

> 当前进度：**P0–P6 已完成，`v1.0.0`**。P5 的越权修复、单元/集成测试、8080 全流程 E2E、20×10 压测和 150 题评测均通过（94.7% 正确率 / 94.0% Hit@5，与基线持平）；P6 的演示数据、3 分钟脚本、架构/API 文档和四张截图已完成。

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

## 启动方式

### 方式一：Docker Compose（单入口）

前置：Docker Desktop / Docker Engine，且宿主机已运行 Ollama（默认 `qwen3.5:9b` + `bge-m3`）。

```powershell
copy .env.example .env
# 修改 .env 里的 POSTGRES_PASSWORD、JWT_SECRET、RAG_SERVICE_TOKEN
docker compose up -d --build
# 或：docker compose --env-file .env -f infra/docker-compose.yml up -d --build
```

浏览器只访问 `http://127.0.0.1:8080`。Nginx 按路径把 `/api/auth|users|roles|permissions|documents` 转给 admin，其余 `/api` 转给 chat；web、rag、PostgreSQL、Redis 都不对宿主机暴露。Compose 启动时会自动执行 Alembic 迁移并写入种子账号。

### 方式二：本地进程（无 Docker）

需要本机已有 PostgreSQL 与 Redis，并创建 `platform_admin`、`platform_chat` 两个库；然后：

```powershell
# 每个服务复制环境变量
copy .env.example .env
copy services\admin\.env.example services\admin\.env
copy services\chat\.env.example services\chat\.env
copy services\rag\.env.example services\rag\.env

# admin：迁移 + 种子
cd services\admin
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --port 8200

# chat：迁移
cd ..\chat
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
python -m alembic upgrade head
uvicorn app.main:app --port 8100

# rag
cd ..\rag
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# 首次索引（rag 已启动）
cd ..\admin
python -m app.reindex
```

统一启动脚本会先跑两个 Alembic 迁移；`-Seed` 会额外写入种子数据：

```powershell
$env:PYTHON_ADMIN = "E:\path\to\admin\.venv\Scripts\python.exe"
$env:PYTHON_CHAT  = "E:\path\to\chat\.venv\Scripts\python.exe"
$env:PYTHON_RAG   = "E:\path\to\rag\.venv\Scripts\python.exe"
.\scripts\dev.ps1 -Service all -Seed
```

要验证单入口，构建前端后启动本地网关（与 `infra/nginx.conf` 的路由等价）：

```powershell
cd web
npm install
npm run build
cd ..
node scripts\gateway.mjs
# http://127.0.0.1:8080
```

开发热更新仍可用 `cd web; npm run dev`，浏览器访问 `:5173`，Vite 代理到三个后端。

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

### P4 已实现

- `admin` 与 `chat` 从 SQLite 切到 PostgreSQL，分别使用 `platform_admin`、`platform_chat` 数据库。
- 两个服务各有一套 Alembic 初始迁移；启动时检查 `alembic_version`，未迁移直接报错，不再依赖 `create_all` 建生产表。
- 新增 `infra/docker-compose.yml`：PostgreSQL、Redis、admin、chat、rag、web、Nginx 七个服务；命名卷保存数据库、Redis AOF 和 Chroma。
- 新增 `infra/nginx.conf` 与 `infra/proxy_params`：只暴露 `:8080`，按路径分发 admin/chat，SSE 关闭缓冲，rag 和数据库不对外。
- 统一根 `.env.example`；Compose 强制要求设置数据库密码，JWT/RAG 令牌仍只放在后端环境变量中。
- `scripts/gateway.mjs` 提供无 Docker 时的等价单入口；`scripts/dev.ps1` 启动前自动执行 Alembic，`-Seed` 可写种子。
- 增加 admin/chat `Dockerfile` 的迁移文件与启动命令，补齐 rag `Dockerfile`。

### P4 验证

```powershell
# 迁移一致性
cd services/admin; python -m alembic check   # No new upgrade operations detected
cd services/chat;  python -m alembic check   # No new upgrade operations detected

# 单入口（8080）跑完整 P3 流程
$env:E2E_WEB="http://127.0.0.1:8080"
$env:E2E_ADMIN="http://127.0.0.1:8080"
$env:E2E_CHAT="http://127.0.0.1:8080"
cd web; node scripts/e2e-p3.mjs             # 30/30 passed
```

本地实测：PostgreSQL 两个库迁移通过；admin/chat/rag 健康检查 `ok`；30 篇文档、20 篇发布并索引、RAG 20 个切片；创建会话后重启 admin/chat/rag，登录、文档、用户、会话和 Chroma 索引均保留。后端测试 admin 33、chat 15、rag 31，前端构建通过、组件测试 12 passed。

### P5 已实现

- viewer 只能看到 `published` 文档：列表按 `document:write` 决定是否包含草稿；草稿详情返回 403；`?status=draft` 返回 403。
- 文档列表/详情缓存按 `all` / `published` 作用域隔离，避免 editor 查询后把草稿缓存给 viewer。
- 补 JWT 过期、篡改、错误 issuer 测试；`/internal/*` 不从 8080 暴露，RAG 内部接口另需服务令牌。
- RAG 系统提示把检索上下文标记为不可信资料，禁止执行文档中的改规则、泄露提示词、调用工具或越权指令。

```powershell
cd services/admin; python -m pytest -q        # 39 passed
cd services/chat;  python -m pytest -q        # 16 passed
cd services/rag;   python -m pytest -q        # 32 passed
cd web; npm test -- --run                     # 12 passed

# 8080 全流程与跨服务验收（需服务已启动）
cd web; node scripts/e2e-p3.mjs               # 30/30 passed
cd ..; node scripts/p5-integration.mjs        # 22 passed / 0 failed
node scripts/p5-load.mjs                      # 20×10，800 请求，0 错误，P95 147 ms
```

压测报告见 `docs/reports/p5-load.json`；P5 汇总见 `docs/reports/p5.md`。

RAG 150 题复跑（原 `rag-agent-kb` FastAPI 语料）：正确率 94.7%、Hit@5 94.0%，与基线持平；报告在 `services/rag/eval/reports/eval_20261207_2150_p5_150.md`。

### P6 已实现

- `services/admin/app/demo_seed.py`：幂等写入 `admin/admin123`、`editor/editor123`、`viewer/viewer123` 与 30 篇种子文档，并重建 20 篇已发布文档的索引。
- `docs/demo.md`：3 分钟演示脚本，覆盖登录、文档管理、发布/索引、知识库问答/引用、viewer 权限边界。
- `web/scripts/capture-p6.mjs`：通过 8080 真实 Edge 生成登录、文档管理、聊天引用、viewer 权限四张截图，输出到 `docs/screenshots/`。
- `docs/architecture.md`、`docs/api.md` 补充 P5 安全边界与 P6 演示入口。

```powershell
# 演示数据（rag 已启动）
cd services/admin
python -m app.demo_seed

# 截图（web 已 build，8080 已启动）
cd web
node scripts/capture-p6.mjs
```

### P6 验证

- 演示数据：30 篇文档（20 篇已发布、10 篇草稿），20 篇已入库，Chroma 20 个切片。
- 四张截图已生成：`docs/screenshots/01-login.png`、`02-documents.png`、`03-chat-citation.png`、`04-viewer-denied.png`。
- 演示脚本从登录到引用、viewer 被拒的整条链路可通过 8080 完成。

## 文档

- `docs/architecture.md`：目标架构和请求链路
- `docs/api.md`：跨服务 API 约定
- `docs/demo.md`：3 分钟演示脚本
- `docs/release-v1.0.0.md`：v1.0.0 发布说明
- `docs/reports/p5.md`：测试、评测与安全报告
- `docs/reports/p5-load.json`：压测原始结果
- `docs/screenshots/`：演示截图
- `MIGRATION.md`：迁移来源和回滚方式
- `三项目整合计划.md`（上级目录）：完整 P0–P6 计划

## 已知限制

- 本机没有 Docker，Compose 配置已完成但未做容器级 `up` 验证；P4 用本地 PostgreSQL + `scripts/gateway.mjs` 做了等价验收。
- Compose 依赖宿主机 Ollama；没有把 Ollama 模型打进镜像。
- 文档同步目前是同步调用 + 状态重试，尚未升级 outbox。
- 只做接口级 RBAC，不做行级 ACL；viewer 可以读取所有已发布文档。
- 本机没有 JMeter/Java，压测使用等价的 Node 脚本；`services/admin/jmeter/rbac_load_test.jmx` 已改为 8080 但未实际执行。
- 150 题复跑指向原 `rag-agent-kb` 的 FastAPI 语料，不是平台 30 篇种子文档；结果用于验证整合后 RAG 链路，不代表演示语料质量。
