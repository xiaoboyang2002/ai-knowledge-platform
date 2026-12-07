# Admin Service

认证、RBAC 与文档主数据服务，是平台唯一签发 JWT 的服务。

## 职责

- 用户登录、JWT 签发与 `/api/auth/me`。
- 用户、角色、权限三层 RBAC。
- 文档 CRUD、草稿/发布/下架、版本号和索引状态。
- 文档发布后调用 RAG 内部接口同步切片；失败记录 `index_status=failed`，支持单篇/全量重建。
- Redis 缓存文档列表与详情，写操作按前缀失效。

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/auth/login` | OAuth2 Password Flow 登录 |
| `GET` | `/api/auth/me` | 当前用户、角色与权限 |
| `GET/POST` | `/api/users` | 用户列表、创建 |
| `PATCH/DELETE` | `/api/users/{id}` | 更新、停用、删除用户 |
| `GET/POST` | `/api/roles` | 角色与权限 |
| `GET/POST` | `/api/documents` | 文档列表、创建 |
| `GET/PATCH/DELETE` | `/api/documents/{id}` | 文档详情、更新、删除 |
| `POST` | `/api/documents/{id}/publish` | 发布并同步 RAG |
| `POST` | `/api/documents/{id}/unpublish` | 下架并删除 RAG 切片 |
| `POST` | `/api/documents/{id}/reindex` | 单篇重建索引 |
| `POST` | `/api/documents/reindex` | 全量重建索引 |

文档可见性：没有 `document:write` 的用户只能看到 `published` 文档；草稿详情和 `status=draft` 筛选返回 403。

## 数据与迁移

- 生产使用 PostgreSQL 数据库 `platform_admin`，表结构由 Alembic 管理。
- 测试使用 SQLite；Redis 不可用时回退进程内 TTL 缓存。
- `python -m app.seed` 写入权限、角色、演示账号和 30 篇种子文档；`python -m app.demo_seed` 额外重建已发布文档索引。

## 运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --port 8200
```

Swagger：`http://127.0.0.1:8200/docs`

## 测试

```powershell
python -m pytest -q
```

当前结果：39 passed，覆盖认证、JWT 异常、权限矩阵、用户/角色、文档 CRUD、文档可见性、索引同步和健康检查。
