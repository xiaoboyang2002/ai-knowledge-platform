# 目标架构

## 请求链路

```text
Browser
  -> Nginx :8080
       -> /                                   web (Vue SPA)
       -> /api/auth|users|roles|permissions   admin :8200
       -> /api/documents                      admin :8200
       -> /api/conversations|chat|meta|health chat  :8100
       -> /internal/*（仅内网）                 rag   :8000
              -> Chroma
              -> bge-m3 / qwen (Ollama)

admin/chat -> PostgreSQL（platform_admin / platform_chat）
admin      -> Redis（权限缓存、文档列表缓存）
rag        -> Chroma 持久卷
```

## 服务职责

| 服务 | 职责 | 不负责 |
|---|---|---|
| `admin` | 用户、角色、权限、文档主库、JWT 签发、审计 | 检索、聊天生成 |
| `chat` | 会话、消息、SSE、普通聊天、知识库模式代理 | 文档主数据、权限模型 |
| `rag` | 切片、向量化、召回、精排、引用、流式回答 | 登录、用户管理、文档 CRUD |

## 认证链路

```text
POST /api/auth/login (admin)
  -> JWT {sub, username, roles, permissions, iss, aud, exp}

Browser -> chat: Authorization: Bearer <jwt>
  -> chat 校验签名、iss、aud、exp
  -> chat 校验 chat:use / document:read
  -> chat -> rag: X-Service-Token + X-User-Id + X-User-Permissions
  -> rag 校验服务令牌，只做检索和生成
```

## 文档发布链路（P2）

```text
admin 建/改文档
  -> 先提交 documents 表（version/index_status）
  -> published: PUT rag /internal/documents/{id}
       -> 删旧切片 -> 按文本切片 -> bge-m3 -> Chroma
       -> metadata: document_id/version/status=published/category
  -> draft/unpublish/delete: DELETE rag /internal/documents/{id}
  -> RAG 失败: index_status=failed，文档仍保存，可重建

chat KB 模式
  -> rag 检索：向量 ∪ BM25 -> 过滤 status=published -> 精排
  -> sources[{document_id, version, title, snippet}]
```

## 前端路由与权限（P3）

```text
/login                    公开
/chat                     登录 + chat:use（知识库模式另需 document:read）
/documents/:id            登录 + document:read，引用跳转的只读页
/admin/documents          登录 + document:write
/admin/users              登录 + user:write
/admin/roles              登录 + role:write

AdminLayout
  -> 侧栏按权限动态显示：文档管理 / 用户管理 / 角色权限
  -> 路由守卫读本地会话权限，无权限回 /chat
  -> 接口 401 清理会话并回 /login
```

聊天页顶部用户菜单显示角色徽标；有写权限时显示“管理后台”。引用 chip 直接链到 `/documents/:id`，新标签打开，不打断当前会话。

## 部署与持久化（P4）

```text
nginx :8080（唯一宿主机端口）
  -> web nginx（静态）
  -> admin :8200
  -> chat :8100
  -> rag :8000（不经 nginx 暴露，由 chat 内网调用）

postgres:16-alpine
  volume pg_data
  database platform_admin -> admin 用户/角色/权限/文档
  database platform_chat  -> chat 会话/消息

redis:7-alpine
  volume redis_data, appendonly yes

rag
  volume rag_data -> /app/data/chroma
```

- `admin`、`chat` 启动命令先执行 `alembic upgrade head`；应用启动时检查 `alembic_version`，未迁移报错。
- `admin` 容器启动时执行一次幂等 `app.seed`，写入演示账号和 30 篇种子文档。
- Nginx 将 `/api/auth|users|roles|permissions|documents` 转给 admin，其余 `/api` 转给 chat；SSE 关闭 `proxy_buffering`。
- 本地无 Docker 时，`scripts/gateway.mjs` 用相同路径规则提供 8080 单入口。

## 安全边界（P5）

```text
viewer（document:read，无 document:write）
  -> GET /api/documents              只返回 published
  -> GET /api/documents?status=draft 403
  -> GET /api/documents/{draft_id}   403
  -> GET /api/documents/{pub_id}     200
  -> POST/PATCH/publish/unpublish     403

editor（document:write）
  -> 可读写全部文档（含草稿），不能管用户/角色

admin（superuser）
  -> 全部权限
```

- 文档列表/详情的缓存键区分 `all` 与 `published` 作用域，避免编辑者查询后把草稿缓存给 viewer。
- JWT 校验签名、`iss`、`aud`、`exp` 与 `type=access`；匿名、篡改、过期统一 401。
- 会话只能由 `owner_id` 本人访问，跨用户返回 404。
- `/internal/*` 不出现在 Nginx/本地网关的转发规则中；rag 内部接口另需 `X-Service-Token`。
- RAG 系统提示把【上下文】标记为不可信资料，禁止执行文档中的改规则、泄露提示词、调用工具或越权指令（P5 回归测试覆盖提示词结构）。

## 演示与交付（P6）

```text
python -m app.demo_seed
  -> 幂等写入 admin/editor/viewer 与 30 篇种子文档
  -> 重建 20 篇 published 文档的 Chroma 索引
  -> 输出 total/indexed/removed/failed

docker compose exec admin python -m app.demo_seed
```

`docs/demo.md` 提供 3 分钟演示脚本；`web/scripts/capture-p6.mjs` 生成登录、文档管理、聊天引用、viewer 权限四张截图。

## 数据归属

- PostgreSQL `platform_admin`：用户、角色、权限、文档、审计。
- PostgreSQL `platform_chat`：会话、消息。
- Chroma：切片和向量，metadata 带 `document_id/version/status/category`。
- Redis：权限缓存、文档列表缓存、后续的 token 黑名单/限流。

## 关键边界

1. 浏览器不直接访问 `rag`。
2. 前端不保存 `X-Service-Token`。
3. `rag` 不查用户数据库，用户权限由 `chat` 传入。
4. 文档只有 `published` 才进入检索索引。
5. 三个服务可以独立跑测试，但生产入口只有一个 Nginx。
