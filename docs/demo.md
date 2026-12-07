# 3 分钟演示脚本

目标：在 `http://127.0.0.1:8080` 一个入口内，演示“登录 → 文档发布 → RAG 检索 → 引用跳转 → 权限边界”。

## 演示前准备

```powershell
# 1. 启动 PostgreSQL、Redis、Ollama；若用 Docker：
copy .env.example .env
# 修改 .env 中的 POSTGRES_PASSWORD / JWT_SECRET / RAG_SERVICE_TOKEN
docker compose up -d --build

# 2. 容器内准备演示数据（幂等，会重建 20 篇已发布文档的索引）
docker compose exec admin python -m app.demo_seed
```

本地无 Docker 时：

```powershell
# 先启动三个服务；首次索引在 rag 启动后执行
cd services\admin
python -m app.demo_seed
# 期望输出 total=30 indexed=20 removed=0 failed=0
```

演示前确认 RAG 已加载 20 个切片：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
# chunks_in_store 应为 20
```

账号：

| 账号 | 密码 | 权限 |
|---|---|---|
| `admin` | `admin123` | 全部 |
| `editor` | `editor123` | 文档读写、聊天 |
| `viewer` | `viewer123` | 已发布文档只读、聊天 |

## 演示流程

### 0:00–0:30 登录与单入口

1. 打开 `http://127.0.0.1:8080`，会进入 `/login`。
2. 用 `admin / admin123` 登录，进入聊天工作台。
3. 指出浏览器只访问 8080：静态页面、`/api/auth`、`/api/documents`、`/api/chat` 都由同一个入口分发。

预期：登录后显示用户名、角色徽标；刷新页面登录态保持。

### 0:30–1:20 文档管理与发布

1. 点右上角用户菜单 →“管理后台”→ 文档管理。
2. 展示 30 篇种子文档：20 篇已发布、10 篇草稿；可按状态、分类、关键词筛选。
3. 打开任意草稿，修改正文并保存，说明版本号会递增。
4. 发布该文档，等待行内状态变成“已发布 / 已入库”。
5. 说明发布动作会调用 RAG 内部接口：删除旧切片、重新切片、bge-m3 向量化、写入 Chroma；失败会显示“同步失败”，可点“重建索引”重试。

### 1:20–2:20 知识库问答与引用

1. 返回聊天页，点“新会话”。
2. 确认“知识库”开关为开启状态。
3. 提问：`请回答：GUIDE 文档 01 的关键词是什么？`
4. 等待流式回答和引用来源出现。
5. 点击引用 chip，打开 `/documents/{id}` 只读页，展示正文和版本信息。

预期：回答基于已发布文档，引用带文档标题和编号；引用页不需要重新登录。

### 2:20–3:00 权限边界

1. 退出登录，用 `viewer / viewer123` 登录。
2. 打开用户菜单：没有“管理后台”入口。
3. 直接访问 `http://127.0.0.1:8080/admin/documents`，会被路由守卫送回 `/chat`。
4. 说明后端同样校验：viewer 只能读取已发布文档，不能写文档、不能管用户/角色；直接请求草稿详情返回 403。

预期：前端隐藏入口 + 后端权限校验双重生效。

## 截图

- `docs/screenshots/01-login.png`：登录页
- `docs/screenshots/02-documents.png`：文档管理
- `docs/screenshots/03-chat-citation.png`：知识库回答与引用
- `docs/screenshots/04-viewer-denied.png`：viewer 无管理入口

重新生成：

```powershell
cd web
npm run build
node scripts/capture-p6.mjs
```

## 故障排查

| 现象 | 处理 |
|---|---|
| 聊天一直转圈 | 确认宿主机 Ollama 已启动，且 `qwen3.5:9b`、`bge-m3` 已拉取 |
| 文档显示“同步失败” | 确认 rag 已启动，点文档行内“重建索引”，或执行 `python -m app.reindex` |
| 8080 打不开 | 确认 `docker compose ps` 中 nginx 为 healthy；本地模式确认 `node scripts/gateway.mjs` 在运行 |
| 登录 401 | 确认 admin 已迁移且已执行 `python -m app.demo_seed`；检查 JWT_SECRET 在 admin/chat 一致 |
| 引用页空白 | 确认文档仍是 published；草稿对 viewer 不开放 |

## 边界说明

- Docker Compose 需要 Docker Engine；本项目开发机未安装 Docker，容器级 `up` 尚未实跑。
- Ollama 留在宿主机，不打进镜像；首次加载模型会较慢。
- 文档同步是同步调用 + 状态重试，不是 outbox；RAG 不可用时文档仍保存为 `failed`。
- 当前只做接口级 RBAC，不做行级 ACL；viewer 可以读取所有已发布文档。
