# 跨服务 API 约定

## P1：认证

### admin 登录

```http
POST /api/auth/login
Content-Type: application/x-www-form-urlencoded

username=admin&password=admin123
```

响应：

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 7200,
  "user": {
    "id": 1,
    "username": "admin",
    "roles": [{"id": 1, "name": "admin"}]
  },
  "permissions": ["user:read", "user:write", "role:read", "role:write", "document:read", "document:write", "chat:use"]
}
```

### chat 校验

```http
GET /api/conversations
Authorization: Bearer <jwt>
```

- 无 token / 过期 / 篡改：401
- 缺少 `chat:use`：403
- 会话只能由 `owner_id` 本人读取、改名、删除

### rag 内部调用

```http
POST /chat
X-Service-Token: <RAG_SERVICE_TOKEN>
X-User-Id: 1
X-User-Permissions: chat:use,document:read
Content-Type: application/json

{"question": "...", "session_id": "kb-...", "mode": "rag", "rerank": true}
```

- `rag` 只接受 `X-Service-Token` 正确的请求。
- 公网 Nginx 不转发 `/internal/*`，P1 阶段 `/chat` 也只在开发网络内使用。

### 浏览器端

- 登录响应写入 `localStorage.platform_token`、`platform_user`、`platform_permissions`。
- 所有 `/api` 请求自动带 `Authorization: Bearer <jwt>`；SSE 的 `/api/chat` 同理。
- 收到 401 时清理本地会话并跳转 `/login`；未登录访问受保护页面由路由守卫拦截。
- 开发期 Vite 将 `/api/auth|users|roles|permissions|documents` 代理到 `admin:8200`，其余 `/api` 代理到 `chat:8100`。

P3 页面路由：

| 路由 | 权限 | 说明 |
|---|---|---|
| `/login` | 公开 | 登录页 |
| `/chat` | 登录 | 聊天、知识库模式、用户菜单 |
| `/admin/documents` | `document:write` | 文档 CRUD、发布/下架、索引状态 |
| `/admin/users` | `user:write` | 用户列表、新建、启停、角色分配 |
| `/admin/roles` | `role:write` | 角色与权限勾选 |
| `/documents/:id` | `document:read` | 引用跳转的只读文档页 |

viewer 只有 `chat:use` 与 `document:read`，因此看不到后台入口；直接访问 `/admin/*` 会被重定向到 `/chat`。

### P4 单入口

- 浏览器最终只访问 `http://<host>:8080`；开发期是 Vite `5173`，生产是 Nginx `8080`。
- Nginx 路径：`/api/auth|users|roles|permissions|documents` → admin；其余 `/api` → chat；`/` → web。
- `/api/health` 是 chat 健康检查，`/api/health` 不经过 admin；admin 的 `/api/health` 只在容器内检查。
- SSE `/api/chat` 必须关闭 `proxy_buffering`（`infra/nginx.conf` 已配置）。
- PostgreSQL：`platform_admin`、`platform_chat` 两个库，结构由 Alembic 管理。

### P5 权限与安全

文档读取按 `document:write` 区分可见范围：

```http
GET /api/documents
Authorization: Bearer <viewer-jwt>
```

- viewer 只返回 `published`，`total` 也只统计已发布文档。
- viewer 传 `status=draft` 返回 403。

```http
GET /api/documents/{id}
Authorization: Bearer <viewer-jwt>
```

- 已发布：200。
- 草稿：403（缺少 `document:write`）。
- editor/admin：可读草稿。

写操作、用户管理、角色管理仍由后端 `require_permission` 校验，前端只负责显隐。匿名、篡改、过期 JWT 均为 401；跨用户访问会话为 404。

## P2：文档同步

admin 文档写接口：

```http
POST /api/documents/{id}/publish
POST /api/documents/{id}/unpublish
POST /api/documents/{id}/reindex
POST /api/documents/reindex
Authorization: Bearer <admin-or-editor-jwt>
```

- 发布：`status=published`，同步 RAG upsert，`index_status=indexed`。
- 下架：`status=draft`，同步 RAG delete，`index_status=not_indexed`。
- RAG 不可用：文档仍保存，`index_status=failed`，`index_error` 记录原因；恢复后调用重建接口。
- 文档字段新增 `version/index_status/indexed_at/index_error`。

### rag 内部文档接口

```http
PUT /internal/documents/{document_id}
X-Service-Token: <RAG_SERVICE_TOKEN>
Content-Type: application/json

{
  "document_id": 31,
  "title": "GUIDE 文档 01",
  "content": "正文",
  "category": "guide",
  "status": "published",
  "version": 2,
  "visibility": "authenticated",
  "owner_id": 1
}
```

```http
DELETE /internal/documents/{document_id}
X-Service-Token: <RAG_SERVICE_TOKEN>
```

写入时先删除该 `document_id` 的旧切片，再按文本重新切片；切片 metadata 包含
`doc_id/document_id/title/ordinal/version/status/category/visibility`。
`status` 不是 `published` 时执行删除，不写入新切片。

### 检索过滤

- 向量召回和 BM25 都只保留 `status=published` 的切片。
- P2 之前的旧切片没有 `status` 字段，为兼容历史语料按已发布处理。
- 引用来源 `sources[]` 增加 `document_id/version/category`，聊天前端显示标题和文档编号。

### 文档状态

```text
index_status: not_indexed | pending | indexed | failed
status:       draft | published
version:      从 1 开始，标题/正文/分类修改时 +1
```

## 错误格式

```json
{"detail": "无效或过期的 token"}
```

- 401：未登录、token 无效/过期
- 403：已登录但缺权限
- 404：资源不存在或不属于当前用户
- 422：参数校验失败
