# 测试、压测与评测报告

日期：2026-12-07

结论：**权限、集成、E2E、压测与 RAG 150 题评测全部通过；检索与回答质量没有明显回退。**

## 1. 自动化测试

| 层 | 命令 | 结果 |
|---|---|---:|
| admin 单元/接口 | `cd services/admin; python -m pytest -q` | 39 passed |
| chat 单元/接口 | `cd services/chat; python -m pytest -q` | 16 passed |
| rag 单元/接口 | `cd services/rag; python -m pytest -q` | 32 passed |
| 前端组件 | `cd web; npm test -- --run` | 12 passed |
| 8080 浏览器 E2E | `cd web; node scripts/e2e-full.mjs` | 30 / 30 passed |
| 跨服务集成 | `node scripts/integration-test.mjs` | 22 passed / 0 failed |

跨服务集成检查覆盖：

- admin、editor、viewer 三个账号登录。
- 匿名访问文档、会话返回 401；篡改 JWT 返回 401。
- admin 与 viewer 的 JWT 都能跨服务调用 chat。
- viewer、editor 访问用户/角色管理返回 403。
- 文档发布后 `index_status=indexed`，RAG 可检索。
- viewer 文档列表只包含 published；草稿详情 403；`status=draft` 403；已发布详情 200。
- 两个用户会话互相隔离，跨用户访问返回 404。
- 8080 不转发 `/internal/*`；直接访问 RAG `/internal` 无令牌返回 401。

## 2. 权限与安全

### 2.1 文档可见性

修复前，viewer 可以通过 `GET /api/documents/{id}` 读取草稿正文，虽然页面隐藏了入口，但接口没有校验 `document:write`。

修复内容：

- `DocumentService.list` 增加 `include_drafts`：无写权限时仓储层只查 published。
- `DocumentService.get_out_or_404` 增加 `include_drafts`：草稿详情对无写权限用户抛 403。
- 文档列表接口对 viewer 的 `status=draft` 直接返回 403。
- 新增 `has_permission` 依赖，路由按 `document:write` 决定列表与详情可见范围。
- 查询缓存 key 区分 `all` / `published` 作用域，避免编辑者查询后把草稿缓存给 viewer。

验证结果：

- viewer 列表 `total` 只统计已发布文档，结果不含草稿。
- viewer 打开草稿详情返回 403。
- editor 仍可读写草稿；admin 不受影响。

### 2.2 JWT 与内部接口

- 补充过期、篡改、错误 issuer 的 JWT 测试，统一返回 401。
- chat 对会话按 `owner_id` 隔离，跨用户返回 404。
- 8080 静态路由不转发 `/internal/*`；RAG 内部接口另需 `X-Service-Token`。
- RAG 系统提示把检索上下文标记为不可信资料，禁止执行文档中的改规则、泄露提示词、调用工具、访问内部接口或越权指令；新增提示词结构测试。

## 3. 压测

脚本：`scripts/load-test.mjs`，20 并发 × 10 轮，共 800 个非 LLM 请求，全部经 8080。

| 指标 | 结果 |
|---|---:|
| 请求数 | 800 |
| 错误 | 0 |
| 平均延迟 | 64 ms |
| P50 | 32 ms |
| P95 | 147 ms |
| 最大 | 900 ms |

分端点 P95：

| 端点 | P95 |
|---|---:|
| `gateway_healthz` | 34 ms |
| `auth_me` | 231 ms |
| `documents` | 167 ms |
| `conversations` | 26 ms |

SSE 单独测试：首 token 938 ms，完整回答 4162 ms，收到 `token` 与 `done` 事件。验收要求非 LLM P95 < 300 ms，实际 147 ms，通过。

说明：压测覆盖网关、认证、文档列表、会话列表等非 LLM 接口；健康检查中等待 Ollama 的耗时不计入业务接口延迟。

## 4. RAG 150 题评测

评测集：150 题，分三层：A 常规题 49、B 文档已改版题 51、C 应拒答题 50；语料为 FastAPI 官方文档 123 篇。

| 指标 | 结果 |
|---|---:|
| 总体正确率 | 94.7% |
| 引用 Hit@5 | 94.0% |
| A 常规题 | 93.9%（错 3） |
| B 文档已改版题 | 94.1%（错 3） |
| C 应拒答题 | 96.0%（错 2） |
| 平均延迟 | 23788 ms |
| P95 延迟 | 39675 ms |
| 出错数 | 0 |

评测命令：

```powershell
cd services/rag
python eval/run_eval.py --modes rag_rerank --hybrid-recall --tag _150
```

逐题结果见 [`services/rag/eval/reports/eval_150.md`](../../services/rag/eval/reports/eval_150.md)。

## 5. 验收对照

| 验收项 | 结果 |
|---|---|
| 后端与前端测试通过 | 通过（87 + 12） |
| 权限矩阵 0 越权 | 通过（22 项集成检查） |
| 非 LLM P95 < 300 ms | 通过（147 ms） |
| RAG 评测无显著回退 | 通过（94.7% / 94.0%） |
| 浏览器 E2E 主链路 | 通过（30 / 30） |
| SSE 首 token / 完整时长 | 通过（938 ms / 4162 ms） |

## 6. 已知限制

- Compose/Nginx 配置已完成，当前交付环境使用本地 PostgreSQL + `scripts/gateway.mjs` 做等价验证，容器级 `up` 建议在 Docker 环境复核。
- 压测使用 Node 脚本等价实现，未依赖 JMeter/Java。
- 文档同步是同步 HTTP + 状态重试，不是 outbox。
- 只做接口级 RBAC，不做行级 ACL；viewer 可读所有已发布文档。
- 150 题评测语料为 FastAPI 官方文档，平台 30 篇种子文档用于功能演示，不代表评测语料质量。
