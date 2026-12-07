# 基础编排

从仓库根目录执行：

```powershell
copy .env.example .env
# 修改 POSTGRES_PASSWORD、JWT_SECRET、RAG_SERVICE_TOKEN
docker compose up -d --build
```

入口：`http://127.0.0.1:8080`。

## 容器

| 服务 | 说明 | 持久化 |
|---|---|---|
| `nginx` | 唯一宿主机入口 `8080` | 无 |
| `web` | Vue 构建产物 + 静态 Nginx | 无 |
| `admin` | 认证、用户/角色、文档主库 | PostgreSQL `platform_admin` |
| `chat` | 会话、SSE、知识库模式 | PostgreSQL `platform_chat` |
| `rag` | 切片、向量、检索 | `rag_data`（Chroma） |
| `postgres` | PostgreSQL 16 | `pg_data` |
| `redis` | 权限/文档缓存 | `redis_data`（AOF） |

RAG 通过 `host.docker.internal` 调用宿主机 Ollama，不会把模型打进镜像；Linux 已通过 `extra_hosts` 映射 `host-gateway`。

## 迁移与种子

- admin / chat 容器启动命令都会先执行 `alembic upgrade head`。
- admin 启动后执行一次幂等 `python -m app.seed`，写入 `admin/admin123`、`editor/editor123`、`viewer/viewer123` 和 30 篇种子文档。
- 首次启动后如需把 20 篇已发布文档写进 Chroma：

```powershell
docker compose exec admin python -m app.reindex
```

## 本地等价方式

无 Docker 时使用 `scripts/gateway.mjs` 提供相同路径规则的 8080 入口，详见根 README 的“启动方式”。
