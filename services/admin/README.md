# RBAC Admin · 项目三（FastAPI 后端业务系统）

一个可本地运行的后台业务 API：**FastAPI + SQLAlchemy 2.0 + PostgreSQL / SQLite + Redis + JWT**，
实现用户 / 角色 / 权限（RBAC）、知识库文档管理（分页、搜索、过滤）、Redis 缓存与失效，以及完整的 pytest 测试。

> 项目一讲“检索怎么做准”，项目二讲“流式怎么打通”，项目三讲“权限怎么管住、接口怎么测稳”。

## 1. 架构

```mermaid
flowchart LR
    subgraph Client
        C["curl / Swagger / 前端"]
    end
    subgraph API["FastAPI :8200"]
        AUTH["JWT 认证"]
        USER["用户 / 角色 / 权限"]
        DOC["文档管理"]
        HEALTH["健康检查"]
    end
    subgraph Service["Service 层"]
        US["UserService"]
        RS["RoleService"]
        DS["DocumentService"]
    end
    subgraph Data
        PG[("PostgreSQL")]
        RD[("Redis 缓存")]
    end
    C --> AUTH
    C --> USER
    C --> DOC
    AUTH --> US
    USER --> US
    USER --> RS
    DOC --> DS
    US --> PG
    RS --> PG
    DS --> PG
    DS --> RD
```

- 生产/联调使用 PostgreSQL，表结构由 Alembic 管理；SQLite 仅用于测试。
- Redis 挂掉会自动退回进程内 TTL 缓存，不影响接口可用性。

## 2. 功能

- JWT 登录，密码使用 Argon2 哈希，不保存明文。
- 用户 / 角色 / 权限三层 RBAC；权限码通过 FastAPI 依赖注入校验。
- 用户管理：分页、搜索、创建、更新、停用、删除、分配角色。
- 角色管理：创建 / 更新权限 / 删除；`admin` 角色受保护，仍关联用户的角色不可删。
- 文档管理：创建、详情、分页、标题/正文搜索、分类与状态过滤、更新、删除。
- 文档发布：`version/index_status/indexed_at/index_error`，发布/下架/重建索引同步到 RAG；RAG 不可用时标记 failed 可重试。
- Redis 缓存：文档列表与详情缓存，写操作按 `documents:` 前缀失效。
- 统一异常处理：400 / 401 / 403 / 404 / 409 返回结构化 `detail`。
- 健康检查：数据库连通性、缓存后端、版本号。
- Swagger / OpenAPI 自动文档。

## 3. 技术栈

| 层 | 选型 |
|---|---|
| Web | FastAPI、Uvicorn、Pydantic v2 |
| 认证 | PyJWT、OAuth2 Password Flow、pwdlib[Argon2] |
| 数据 | SQLAlchemy 2.0、PostgreSQL 16、Alembic；SQLite 仅测试 |
| 缓存 | Redis 7；不可用时内存 TTL 兜底 |
| 测试 | pytest、pytest-cov、httpx TestClient |
| 部署 | Docker、Docker Compose |
| 压测 | Apache JMeter |

## 4. 目录

```
rbac-admin/
├── app/
│   ├── main.py                 # FastAPI 入口、CORS、异常处理
│   ├── config.py               # pydantic-settings 配置
│   ├── db.py                   # Engine / Session / Base
│   ├── models.py               # User / Role / Permission / Document
│   ├── schemas.py              # Pydantic 请求响应模型
│   ├── security.py             # Argon2 哈希、JWT 签发与解析
│   ├── dependencies.py         # 当前用户、权限依赖
│   ├── cache.py                # Redis + 内存兜底缓存
│   ├── seed.py                 # 权限/角色/用户/30 篇文档种子
│   ├── routers/                # auth / users / roles / permissions / documents / health
│   ├── repositories/           # 数据访问层
│   └── services/               # 业务编排层
├── tests/                      # pytest：认证、RBAC、CRUD、缓存、健康检查
├── jmeter/
│   └── rbac_load_test.jmx      # 20 并发 × 10 轮：登录 + 文档列表
├── scripts/
│   ├── eval_projects.py        # 项目一/二/三接口级自动化评测
│   └── run_jmeter.ps1          # JMeter 非 GUI 压测入口
├── reports/                    # 评测/压测报告（运行后生成）
├── Dockerfile
├── docker-compose.yml          # api + postgres + redis
├── .env.example
└── README.md
```

## 5. 快速开始

```powershell
cd rbac-admin
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8200
```

- Swagger：<http://127.0.0.1:8200/docs>
- 健康检查：<http://127.0.0.1:8200/api/health>

### 演示账号

| 账号 | 密码 | 角色 | 权限 |
|---|---|---|---|
| `admin` | `admin123` | admin + superuser | 全部 |
| `editor` | `editor123` | editor | 文档读写 |
| `viewer` | `viewer123` | viewer | 文档只读 |

> 这些是演示账号，部署到任何可访问环境前必须改掉 `SEED_ADMIN_PASSWORD` 和 `JWT_SECRET`。

## 6. API

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/api/auth/login` | 公开 | OAuth2 表单登录，返回 JWT |
| GET | `/api/auth/me` | 登录 | 当前用户与角色 |
| GET | `/api/users` | `user:read` | 用户分页/搜索 |
| POST | `/api/users` | `user:write` | 新建用户并分配角色 |
| GET/PATCH/DELETE | `/api/users/{id}` | `user:read` / `user:write` | 详情/更新/删除 |
| GET | `/api/roles` | `role:read` | 角色列表（含权限） |
| POST | `/api/roles` | `role:write` | 新建角色并分配权限 |
| GET/PATCH/DELETE | `/api/roles/{id}` | `role:read` / `role:write` | 详情/更新/删除 |
| GET/POST | `/api/permissions` | `role:read` / `role:write` | 权限列表/新建 |
| GET | `/api/documents` | `document:read` | 分页、搜索、分类/状态过滤 |
| POST | `/api/documents` | `document:write` | 新建文档 |
| GET/PATCH/DELETE | `/api/documents/{id}` | `document:read` / `document:write` | 详情/更新/删除 |
| POST | `/api/documents/{id}/publish` | `document:write` | 发布并同步 RAG |
| POST | `/api/documents/{id}/unpublish` | `document:write` | 下架并删除 RAG 切片 |
| POST | `/api/documents/{id}/reindex` | `document:write` | 单篇重建索引 |
| POST | `/api/documents/reindex` | `document:write` | 全部重建索引 |
| GET | `/api/health` | 公开 | DB / 缓存健康检查 |
| GET | `/api/meta` | 公开 | 版本与文档地址 |

登录示例：

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8200/api/auth/login `
  -Body @{ username = "admin"; password = "admin123" }
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod "http://127.0.0.1:8200/api/documents?page=1&page_size=5&search=文档" -Headers $headers
```

## 7. 测试与覆盖率

```powershell
python -m pytest
python -m pytest --cov=app --cov-report=term-missing
```

当前结果：

| 项目 | 结果 |
|---|---|
| pytest | **33 passed** |
| 覆盖率 | **85%** |
| 覆盖范围 | 登录/失败登录、JWT 校验、用户 CRUD、角色权限、403 越权、文档 CRUD、分页搜索、过滤、404/409、健康检查、权限创建 |

测试用 SQLite 内存库 + 依赖覆盖，不依赖 PostgreSQL 或 Redis；密码哈希与真实环境一致。

## 8. Docker Compose

总仓的编排在根目录：

```powershell
cd ..\..
copy .env.example .env
docker compose up -d --build
docker compose ps
docker compose logs -f admin
```

- 浏览器入口：<http://localhost:8080>（Nginx），admin 不单独暴露。
- PostgreSQL：容器内 `postgres:5432`，数据在命名卷 `pg_data`；两个库 `platform_admin/platform_chat`。
- Redis：容器内 `redis:6379`。
- 容器启动先执行 `alembic upgrade head`，再执行 `python -m app.seed`；后续可用 `docker compose exec admin python -m app.reindex` 建索引。

```powershell
docker compose down       # 保留数据
docker compose down -v    # 连 PostgreSQL/Redis/Chroma 数据一起删
```

> 本机没有安装 Docker，P4 的容器编排只做了 YAML 结构校验；本地用 PostgreSQL + `scripts/gateway.mjs` 完成等价验收。

## 9. JMeter 并发测试

```powershell
# 先启动 API
.\scripts\run_jmeter.ps1 -HostName 127.0.0.1 -Port 8200
```

或直接使用 JMX 里的默认地址：

```powershell
jmeter -n -t jmeter\rbac_load_test.jmx `
  -l reports\jmeter.jtl -e -o reports\jmeter-report
```

场景：20 个线程、10 秒 ramp-up、每线程 10 轮；先登录提取 `access_token`，再并发请求文档列表。报告在 `reports/jmeter-report/index.html`。

本机实测（Windows + 本机 Redis + SQLite 演示库）：

| 指标 | 全链路 |
|---|---:|
| 样本数 | 400（200 次登录 + 200 次文档查询） |
| 错误率 | 0.00% |
| 吞吐 | 38.9 req/s |
| 平均响应 | 40 ms |
| 中位数 | 37 ms |
| P95 | 82 ms |
| P99 | 111 ms |
| 最大响应 | 117 ms |

分接口：登录平均 73 ms（P95 90 ms），文档列表平均 7 ms（P95 10 ms）。完整报告在 `reports/jmeter-report/`，摘要见 `reports/jmeter_summary.md`。

> 上表为服务和 Redis 预热后的复测；首次冷运行平均 82 ms、P95 213 ms、最大 561 ms，两轮均 0 错误。

> JMeter 不是 Python 依赖，需要单独安装；本机用 Apache JMeter 5.6.3 + Java 8 实际跑过。

## 10. 三项目自动化评测

```powershell
python scripts/eval_projects.py
```

脚本会检查项目一 `/health`、项目二 `/api/health` 与 `/api/meta`、项目三健康检查/管理员登录/文档分页，输出 `reports/project_eval.md`，并列出失败项作为缺陷清单。

最近一次本机结果：

| 项目 | 检查 | 结果 |
|---|---|---|
| 项目一 RAG | 健康检查 | PASS |
| 项目二 AI Chat | 健康检查、元信息 | PASS |
| 项目三 RBAC | 健康检查、管理员登录、文档分页 | PASS |

## 11. 关键设计

- **分层**：router 只做参数与响应，service 负责业务规则，repository 负责 SQL；权限判断集中在 `require_permission`。
- **权限模型**：用户多对多角色，角色多对多权限；权限码如 `document:write`，避免把角色名硬编码进接口。
- **JWT**：`sub` 存用户 ID，`exp` 两小时；当前用户每次从数据库读取，停用账号立即失效。
- **密码**：Argon2 哈希；演示账号只在 seed 时写入。
- **缓存**：列表 key 包含分页/搜索/过滤参数，详情 key 为 `documents:item:{id}`；写操作统一按前缀失效，避免脏读。
- **缓存降级**：Redis 连接失败时切内存 TTL，健康检查会显示 `memory`，方便本地无 Redis 运行。
- **分页**：统一 `Page[T]`，默认 10 条、最大 100 条，SQL 侧 limit/offset，不把全表读进内存。
- **异常**：业务异常统一 `AppError`，由全局 handler 转 JSON，避免 500 泄漏堆栈。

## 12. 已知限制

- 本服务不单独提供前端页面；总仓 `web/` 是统一工作台，Nginx 入口见根目录 `infra/`。
- 只有 access token，没有 refresh token / 主动吊销列表；生产可加 Redis 黑名单。
- 权限是接口级 RBAC，没有行级/字段级权限。
- 缓存失效使用前缀删除，适合当前规模；数据量更大时可按文档 ID 维护索引。
- 总仓 Docker Compose 尚未在本机实际启动；首次部署需确认 8080 入口、PostgreSQL 密码和 Ollama 可用。
- JMeter 结果是本机 20 并发 ×10 轮的小规模压测，不代表生产容量；更大并发需另跑并观察 PostgreSQL/Redis。

## 13. 开发排期（10 个工作日）

| 天 | 任务 | 产出 |
|---|---|---|
| D1 | 项目骨架、配置、SQLAlchemy 模型 | 可启动的 FastAPI |
| D2 | JWT 登录、Argon2、当前用户依赖 | `/api/auth/login`、`/api/auth/me` |
| D3 | 用户 CRUD、角色分配、403 越权 | 用户接口 + 测试 |
| D4 | 角色/权限 CRUD、admin 保护 | 角色接口 + 测试 |
| D5 | 文档 CRUD、分页搜索过滤 | 文档接口 |
| D6 | Redis 缓存、失效、内存降级 | 缓存链路 |
| D7 | 种子数据、Swagger、异常处理 | 可演示数据 |
| D8 | pytest 覆盖率、边界用例 | 33 passed（P2 后） |
| D9 | Dockerfile、Compose、JMeter | 部署与压测脚本 |
| D10 | 三项目评测脚本、README、收尾 | 交付仓库 |
