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
- 收到 401 时清理本地会话并跳转 `/login`；未登录访问 `/chat` 由路由守卫拦截。
- 开发期 Vite 将 `/api/auth|users|roles|permissions|documents` 代理到 `admin:8200`，其余 `/api` 代理到 `chat:8100`。

## P2：文档同步（待实现）

```http
PUT /internal/documents/{document_id}
X-Service-Token: <RAG_SERVICE_TOKEN>

{
  "document_id": 31,
  "title": "GUIDE 文档 01",
  "content": "正文",
  "category": "guide",
  "status": "published",
  "version": 2,
  "owner_id": 1,
  "visibility": "authenticated"
}
```

```http
DELETE /internal/documents/{document_id}
X-Service-Token: <RAG_SERVICE_TOKEN>
```

## 错误格式

```json
{"detail": "无效或过期的 token"}
```

- 401：未登录、token 无效/过期
- 403：已登录但缺权限
- 404：资源不存在或不属于当前用户
- 422：参数校验失败
