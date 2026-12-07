# Chat Service

会话、消息与流式聊天服务。负责普通聊天和知识库模式，把 RAG 的内部流式结果转发给浏览器。

## 职责

- 校验平台 JWT，按 `owner_id` 隔离会话；跨用户访问返回 404。
- 会话和消息 CRUD，PostgreSQL `platform_chat` 持久化。
- 普通聊天直接调用 Ollama；知识库模式调用 RAG `/chat`，转发 SSE。
- SSE 事件保持 `sources → token → done`，前端据此渲染引用和流式文本。
- `/internal/*` 不对外暴露，调用 RAG 时带 `X-Service-Token`。

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET/POST` | `/api/conversations` | 会话列表、创建 |
| `PATCH/DELETE` | `/api/conversations/{id}` | 改名、删除 |
| `GET` | `/api/conversations/{id}/messages` | 消息历史 |
| `POST` | `/api/chat` | SSE 流式聊天 |
| `GET` | `/api/health` | 服务健康检查 |

## 运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
python -m alembic upgrade head
uvicorn app.main:app --port 8100
```

`JWT_SECRET` 必须与 admin 一致；`RAG_SERVICE_TOKEN` 必须与 rag 一致。

## 测试

```powershell
python -m pytest -q
```

当前结果：16 passed，覆盖登录、过期/篡改 JWT、会话隔离、消息历史和流式转发。
