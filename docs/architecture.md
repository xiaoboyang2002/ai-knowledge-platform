# 目标架构

## 请求链路

```text
Browser
  -> Nginx :8080
       -> /                                   web (Vue SPA)
       -> /api/auth|users|roles|permissions   admin :8200
       -> /api/documents                      admin :8200
       -> /api/conversations|chat             chat  :8100
       -> /internal/*（仅内网）                 rag   :8000
              -> Chroma
              -> bge-m3 / qwen (Ollama)
              -> PostgreSQL / Redis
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

## 数据归属

- PostgreSQL `auth` schema：用户、角色、权限、文档、审计。
- PostgreSQL `chat` schema：会话、消息。
- Chroma：切片和向量，metadata 带 `document_id/version/status/category`。
- Redis：权限缓存、文档列表缓存、后续的 token 黑名单/限流。

## 关键边界

1. 浏览器不直接访问 `rag`。
2. 前端不保存 `X-Service-Token`。
3. `rag` 不查用户数据库，用户权限由 `chat` 传入。
4. 文档只有 `published` 才进入检索索引。
5. 三个服务可以独立跑测试，但生产入口只有一个 Nginx。
