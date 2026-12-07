# RAG 评测报告（150 题）

- 评测集：`eval/eval_set.jsonl`，共 150 题（A 常规 49 / B 文档已改版 51 / C 应拒答 50），语料：FastAPI 官方文档（123 篇）
- 判定方式：A/B 层 = 答案关键词全部命中（答案开头若先说“资料中未找到”则判错，视为召回失败）+ 引用 Hit@5；C 层 = 语料里没有的内容，答案开头明确表示资料未提及才算对，没有拒答而直接给出配置算编造
- 模型：Ollama 本地 Qwen（关闭思考模式）+ bge-m3 Embedding，运行于同一台开发机

## 1. 总览（全题）

| 模式 | 正确率 | 引用 Hit@5 | 平均延迟 (ms) | P50 (ms) | P95 (ms) | 出错数 |
|---|---|---|---|---|---|---|
| RAG + 混合精排 | 94.7% | 94.0% | 23788 | 22613 | 39675 | 0 |

## 2. 分层正确率

| 模式 | A 常规题（49 题） | B 文档已改版题（51 题） | C 应拒答题（50 题） |
|---|---|---|---|
| RAG + 混合精排 | 93.9%（错 3） | 94.1%（错 3） | 96.0%（错 2） |

## 3. 分层明细

### A 常规题

| 模式 | 正确率 | 引用 Hit@5 | 开头即说“没找到”（召回失败） | 平均延迟 (ms) | 答错的题目 |
|---|---|---|---|---|---|
| RAG + 混合精排 | 93.9% | 93.9% | 2 | 30019 | #1, #13, #44 |

### B 文档已改版题

| 模式 | 正确率 | 引用 Hit@5 | 开头即说“没找到”（召回失败） | 平均延迟 (ms) | 答错的题目 |
|---|---|---|---|---|---|
| RAG + 混合精排 | 94.1% | 94.1% | 1 | 24150 | #76, #90, #150 |

### C 应拒答题

| 模式 | 正确率 | 知识库拒答后附代码 | 承认没有但给了配置（编造） | 只承认没有、不编配置 | 不拒答直接作答 | 平均延迟 (ms) | 判错的题目 |
|---|---|---|---|---|---|---|---|
| RAG + 混合精排 | 96.0% | 5 | 1 | 3 | 1 | 17311 | #138, #148 |

## 4. 逐题结果

| # | 层 | 问题 | 期望文档 | RAG + 混合精排 |
|---|---|---|---|---|
| 1 | A | FastAPI 是基于哪两个库构建的？ | `index.md` | ✗/Y/27824ms |
| 2 | A | FastAPI 官方宣称它的性能与哪些框架/语言相当？ | `index.md` | ✓/Y/11809ms |
| 3 | A | 写出一个最小的 FastAPI 应用，并说明如何用 uvicorn 启动它 | `tutorial/first-steps.md` | ✓/N/28248ms |
| 4 | A | 如何让开发服务器在代码修改后自动重载？ | `tutorial/first-steps.md` | ✓/N/21222ms |
| 5 | A | 路径参数声明为 int 类型后，FastAPI 会自动对它做哪些处理？ | `tutorial/path-params.md` | ✓/Y/23691ms |
| 6 | A | 为什么路径 /users/me 必须定义在 /users/{user_id} 之前？ | `tutorial/path-params.md` | ✓/Y/17814ms |
| 7 | A | 如何限制路径参数 item_id 的取值范围在 1 到 1000 之间？ | `tutorial/path-params-numeric-validations.md` | ✓/Y/25444ms |
| 8 | A | 查询参数 limit 要设置默认值 10 且可选，应该怎么写？ | `tutorial/query-params.md` | ✓/Y/22876ms |
| 9 | A | 如何声明一个必填的查询参数？ | `tutorial/query-params.md` | ✓/Y/18691ms |
| 10 | A | bool 类型的查询参数传入 yes、on、1 时会被如何转换？ | `tutorial/query-params.md` | ✓/Y/34589ms |
| 11 | A | 如何用 Pydantic 模型把多个查询参数组织在一起？用哪个函数声明？ | `tutorial/query-param-models.md` | ✓/Y/21352ms |
| 12 | A | 如何用 Pydantic 模型接收 JSON 请求体？ | `tutorial/body.md` | ✓/Y/24995ms |
| 13 | A | 如何给请求体字段增加校验，例如价格 price 必须大于 0？ | `tutorial/body-fields.md` | ✗/N/18843ms |
| 14 | A | 同时接收 item 和 user 两个请求体参数时，发送的 JSON 应该是什么结构？ | `tutorial/body-multiple-params.md` | ✓/Y/22613ms |
| 15 | A | 请求体中的嵌套对象（item 里包含 image）应该如何定义？ | `tutorial/body-nested-models.md` | ✓/Y/36912ms |
| 16 | A | PUT 更新资源时，如何只更新客户端传入的字段，避免把未传字段置空？ | `tutorial/body-updates.md` | ✓/Y/39593ms |
| 17 | A | 如何声明请求头参数 user_agent 并自动把下划线转换为连字符？ | `tutorial/header-params.md` | ✓/Y/34072ms |
| 18 | A | 如何读取 Cookie 参数 session_id？ | `tutorial/cookie-params.md` | ✓/Y/31679ms |
| 19 | A | 如何接收表单字段 username 和 password？需要什么依赖？ | `tutorial/request-forms.md` | ✓/Y/45623ms |
| 20 | A | 如何接收上传文件？异步读写文件内容用什么类型？ | `tutorial/request-files.md` | ✓/Y/38587ms |
| 21 | A | 同时接收表单和文件时，请求的 Content-Type 必须是什么格式？ | `tutorial/request-forms-and-files.md` | ✓/Y/31257ms |
| 22 | A | 如何抛出一个返回 404 状态并带自定义详情的 HTTP 异常？ | `tutorial/handling-errors.md` | ✓/Y/32894ms |
| 23 | A | 如何自定义 HTTPException 的响应体？用哪个装饰器注册处理器？ | `tutorial/handling-errors.md` | ✓/Y/38603ms |
| 24 | A | response_model 的作用是什么？它会对返回数据做哪些处理？ | `tutorial/response-model.md` | ✓/Y/40670ms |
| 25 | A | 如何让路径操作成功时返回 201 状态码？ | `tutorial/response-status-code.md` | ✓/Y/37483ms |
| 26 | A | 如何在响应中添加自定义 Header（例如 X-Cat-Dog）？ | `advanced/response-headers.md` | ✓/Y/40407ms |
| 27 | A | 如何给 API 设置 title、version、description 等元数据？ | `tutorial/metadata.md` | ✓/Y/47145ms |
| 28 | A | 如何用 @app.middleware('http') 创建中间件并在响应头加自定义字段？ | `tutorial/middleware.md` | ✓/Y/36627ms |
| 29 | A | 如何配置 CORS 允许所有来源？需要添加哪个中间件？ | `tutorial/cors.md` | ✓/Y/42282ms |
| 30 | A | 如何把 ./static 目录挂载到 /static 路径提供静态文件？ | `tutorial/static-files.md` | ✓/Y/39452ms |
| 31 | A | 如何给路径操作添加后台任务？参数名是什么？ | `tutorial/background-tasks.md` | ✓/Y/38861ms |
| 32 | A | 依赖注入用哪个函数声明？依赖的返回值在路径操作中如何使用？ | `tutorial/dependencies/index.md` | ✓/Y/48402ms |
| 33 | A | 如何把一个类作为依赖注入？类名后面加不加括号有什么区别？ | `tutorial/dependencies/classes-as-dependencies.md` | ✓/Y/39675ms |
| 34 | A | 带 yield 的依赖里，yield 之后的代码在什么时候执行？ | `tutorial/dependencies/dependencies-with-yield.md` | ✓/Y/47893ms |
| 35 | A | 如何把某个依赖应用到应用中所有路径操作？ | `tutorial/dependencies/global-dependencies.md` | ✓/Y/17939ms |
| 36 | A | 如何用 OAuth2PasswordBearer 声明 token 并在路径操作中获取它？ | `tutorial/security/first-steps.md` | ✓/Y/28934ms |
| 37 | A | 如何生成和校验 JWT？密码哈希用什么库？ | `tutorial/security/oauth2-jwt.md` | ✓/Y/23022ms |
| 38 | A | 如何根据 token 获取当前用户，凭证无效时返回什么状态码？ | `tutorial/security/get-current-user.md` | ✓/Y/22142ms |
| 39 | A | 如何使用 TestClient 测试 FastAPI 应用并断言响应？ | `tutorial/testing.md` | ✓/Y/29187ms |
| 40 | A | 使用 SQLModel 时，创建数据库和表的函数是什么？ | `tutorial/sql-databases.md` | ✓/Y/16453ms |
| 41 | A | 大型项目拆分时如何用 APIRouter 组织路由并挂到 app 上？ | `tutorial/bigger-applications.md` | ✓/Y/25287ms |
| 42 | A | 如何实现 Server-Sent Events 服务端推送？需要哪个响应类？ | `tutorial/server-sent-events.md` | ✓/Y/25014ms |
| 43 | A | 如何用 StreamingResponse 返回 JSON Lines（ndjson）流？ | `tutorial/stream-json-lines.md` | ✓/Y/22021ms |
| 44 | A | 如何基于 BaseHTTPMiddleware 编写自定义中间件？要重写哪个方法？ | `advanced/middleware.md` | ✗/Y/19189ms |
| 45 | A | 如何为响应添加自定义 Header？可以直接设置 response.header 也可以返回 Response 对象吗？ | `advanced/response-headers.md` | ✓/Y/31944ms |
| 46 | A | 如何用 async 生成器配合 StreamingResponse 返回流式数据？ | `advanced/stream-data.md` | ✓/Y/30111ms |
| 47 | A | 官方 Dockerfile 示例为什么要用多阶段构建并加 --no-cache-dir？ | `deployment/docker.md` | ✓/Y/26303ms |
| 48 | C | 如何让本地开发环境使用 HTTPS？推荐用什么工具生成本地证书？ | `` | ✓/-/22918ms |
| 49 | A | 如何在测试中覆盖依赖（dependency overrides）以替换真实依赖？ | `advanced/testing-dependencies.md` | ✓/Y/21317ms |
| 50 | A | 如何定义 WebSocket 端点并接受客户端连接？ | `advanced/websockets.md` | ✓/Y/23955ms |
| 51 | B | 如何用 Pydantic Settings 读取环境变量并做类型校验？ | `advanced/settings.md` | ✓/Y/23780ms |
| 52 | B | 如何限制请求体的大小？max_body_size 在哪里设置？ | `advanced/request-body-limits.md` | ✓/Y/31378ms |
| 53 | B | 表单字段和文件的数量与大小限制用哪个配置？max_fields 默认值是多少？ | `advanced/request-body-limits.md` | ✓/Y/38105ms |
| 54 | B | 如何允许没有 Content-Type 头的请求？FastAPI 为什么要严格检查 Content-Type？ | `advanced/strict-content-type.md` | ✓/Y/18866ms |
| 55 | B | 如何为 FastAPI 开启 OpenTelemetry 遥测？需要安装什么 extras，哪个环境变量可以自动配置？ | `advanced/opentelemetry.md` | ✓/Y/20302ms |
| 56 | B | 测试中如何触发 lifespan（startup/shutdown）？TestClient 要怎么用？ | `advanced/testing-events.md` | ✓/Y/27308ms |
| 57 | B | 如何从 FastAPI 应用生成 TypeScript SDK？用什么工具？ | `advanced/generate-clients.md` | ✓/Y/17252ms |
| 58 | B | fastapi dev 默认开启什么功能？它会设置哪个环境变量？ | `fastapi-cli.md` | ✓/Y/11685ms |
| 59 | B | 如何在 pyproject.toml 中配置 FastAPI 应用的入口（entrypoint）？ | `fastapi-cli.md` | ✓/Y/26856ms |
| 60 | B | 用 FastAPI 流式返回 SSE 需要设置哪个 response_class？从哪个模块导入？ | `tutorial/server-sent-events.md` | ✓/Y/19265ms |
| 61 | B | ServerSentEvent 对象可以设置哪些字段？ | `tutorial/server-sent-events.md` | ✓/Y/23946ms |
| 62 | B | SSE 使用什么 Content-Type？事件之间如何分隔、包含哪些字段？ | `tutorial/server-sent-events.md` | ✓/Y/18531ms |
| 63 | B | PATCH 部分更新时，用 exclude_unset 取出已设置的字段后，用模型的哪个方法合并更新？ | `tutorial/body-updates.md` | ✓/Y/15231ms |
| 64 | B | 应用部署在反向代理后面时，如何让服务器正确识别 X-Forwarded-Proto / X-Forwarded-Host？ | `advanced/behind-a-proxy.md` | ✓/Y/21898ms |
| 65 | B | 代理去掉了 /api/v1 路径前缀时，如何让 docs 和 OpenAPI 正确工作？ | `advanced/behind-a-proxy.md` | ✓/Y/25567ms |
| 66 | B | 如何通过环境变量 OPENAPI_URL 禁用 OpenAPI 和文档界面？ | `how-to/conditional-openapi.md` | ✓/Y/17413ms |
| 67 | B | 如何为路径操作指定 OpenAPI 的 operationId？如何用函数名自动生成？ | `advanced/path-operation-advanced-configuration.md` | ✓/Y/21509ms |
| 68 | B | 如何把某个路径操作从 OpenAPI schema 和自动文档中隐藏？ | `advanced/path-operation-advanced-configuration.md` | ✓/Y/16827ms |
| 69 | B | Pydantic 模型的 bytes 字段如何在 JSON 中以 Base64 传输？用哪个配置项？ | `advanced/json-base64-bytes.md` | ✓/Y/27568ms |
| 70 | B | 如何把另一个独立的 FastAPI 应用挂载到某个路径并拥有独立的 OpenAPI 和文档？ | `advanced/sub-applications.md` | ✓/Y/19716ms |
| 71 | B | 如何把 Flask / Django 这类 WSGI 应用挂到 FastAPI？WSGIMiddleware 应从哪个包导入？ | `advanced/wsgi.md` | ✓/Y/28105ms |
| 72 | B | 如何编写异步测试？pytest 要用哪个 marker，HTTPX 用哪个客户端类？ | `advanced/async-tests.md` | ✓/Y/26534ms |
| 73 | B | 如何用 TestClient 测试 WebSocket 端点？ | `advanced/testing-websockets.md` | ✓/Y/24253ms |
| 74 | B | 如何自定义 OpenAPI schema，例如添加 ReDoc 的 x-logo？ | `how-to/extending-openapi.md` | ✓/Y/31469ms |
| 75 | B | 如何让 Swagger UI / ReDoc 使用自定义（自托管）的 JS 和 CSS 资源？有哪些参数？ | `how-to/custom-docs-ui-assets.md` | ✓/Y/38409ms |
| 76 | B | OpenAPI 中如何描述“本 API 去调用外部 API”的回调（callback）？ | `advanced/openapi-callbacks.md` | ✗/Y/26909ms |
| 77 | B | OpenAPI Webhooks 从哪个 OpenAPI / FastAPI 版本开始支持？如何在应用中声明？ | `advanced/openapi-webhooks.md` | ✓/Y/21869ms |
| 78 | B | lifespan 事件如何用异步上下文管理器编写？yield 前后分别做什么？ | `advanced/events.md` | ✓/Y/21557ms |
| 79 | B | @app.on_event("startup") 这种写法现在是什么状态？官方推荐用什么替代？ | `advanced/events.md` | ✓/Y/23845ms |
| 80 | B | 官方 JWT 教程现在安装哪个 Python 库来生成和校验 JWT？ | `tutorial/security/oauth2-jwt.md` | ✓/Y/15166ms |
| 81 | B | 为什么需要 UserIn / UserOut 这类多个模型？密码字段应该如何处理？ | `tutorial/extra-models.md` | ✓/Y/27276ms |
| 82 | B | FastAPI() 构造函数可以设置哪些元数据参数？至少列出 4 个。 | `tutorial/metadata.md` | ✓/Y/18537ms |
| 83 | B | 如何为路径操作添加标签（tags）并在文档中分组？ | `tutorial/metadata.md` | ✓/Y/24579ms |
| 84 | B | 如何在 OpenAPI 中声明 API 的 servers 地址？ | `tutorial/metadata.md` | ✓/Y/24515ms |
| 85 | B | Query() 除了 min_length / max_length 还支持哪些参数？alias、deprecated、include_in_schema 怎么用？ | `tutorial/query-params-str-validations.md` | ✓/Y/26052ms |
| 86 | B | 如何在代码里直接调用 uvicorn.run 启动应用，以便打断点调试？ | `tutorial/debugging.md` | ✓/Y/24042ms |
| 87 | B | 如何用多个 worker 进程启动服务？在 Kubernetes 上建议这样做吗？ | `deployment/server-workers.md` | ✓/Y/33469ms |
| 88 | B | 如何固定 fastapi[standard] 的版本范围以避免破坏性变更？ | `deployment/versions.md` | ✓/Y/25990ms |
| 89 | B | jsonable_encoder 的作用是什么？ | `tutorial/encoder.md` | ✓/Y/22667ms |
| 90 | B | Pydantic / FastAPI 支持哪些额外的数据类型？举 3 个例子。 | `tutorial/extra-data-types.md` | ✗/N/23676ms |
| 91 | B | 如何用 yield 流式返回 JSON Lines（每行一个 JSON）？ | `tutorial/stream-json-lines.md` | ✓/Y/32607ms |
| 92 | B | response_class=StreamingResponse 时，yield 出来的内容会被如何处理？ | `advanced/stream-data.md` | ✓/Y/28982ms |
| 93 | B | 直接返回 JSONResponse / Response 时如何设置 status_code 和 content？ | `advanced/response-directly.md` | ✓/N/26524ms |
| 94 | B | 如何返回额外的 HTTP 状态码（例如 418）？ | `advanced/additional-status-codes.md` | ✓/Y/25070ms |
| 95 | B | 什么情况下应该直接使用 Request 对象？直接读 body 有什么代价？ | `advanced/using-request-directly.md` | ✓/Y/26050ms |
| 96 | B | 如何用 StaticFiles 托管前端 SPA 并把 index.html 设为 fallback？ | `tutorial/frontend.md` | ✓/Y/28159ms |
| 97 | B | 如何使用 Jinja2Templates 渲染并返回模板？ | `advanced/templates.md` | ✓/Y/26423ms |
| 98 | B | 如何用 app.add_middleware() 添加中间件？内置的 HTTPSRedirectMiddleware / TrustedHostMiddleware 有什么用？ | `advanced/middleware.md` | ✓/Y/22198ms |
| 99 | B | 带 yield 的依赖里，yield 之后的代码什么时候执行？一个依赖可以 yield 几次？ | `tutorial/dependencies/dependencies-with-yield.md` | ✓/Y/20331ms |
| 100 | B | FastAPI 官方为 AI 编程助手提供了什么？如何安装？ | `ai-development.md` | ✓/Y/21286ms |
| 101 | C | FastAPI 内置的限流（rate limit）中间件怎么配置？ | `` | ✓/-/20858ms |
| 102 | C | 如何用 FastAPI 实现文件断点续传 / 分片上传？ | `` | ✓/-/17524ms |
| 103 | C | FastAPI 内置的定时任务调度器（cron）怎么用？ | `` | ✓/-/15865ms |
| 104 | C | 如何用 FastAPI 对接 gRPC 服务？ | `` | ✓/-/21179ms |
| 105 | C | FastAPI 内置的国际化（i18n）中间件怎么配置？ | `` | ✓/-/17633ms |
| 106 | C | FastAPI 内置的请求幂等（Idempotency-Key）支持怎么开启？ | `` | ✓/-/10632ms |
| 107 | C | 如何让 FastAPI 自动暴露 Prometheus 的 /metrics 端点？ | `` | ✓/-/17173ms |
| 108 | C | FastAPI 内置的熔断器（circuit breaker）怎么配置？ | `` | ✓/-/10072ms |
| 109 | C | 官方文档里如何把 FastAPI 部署为 Windows 服务（NSSM）？ | `` | ✓/-/23200ms |
| 110 | C | FastAPI 官方对 PyPy 的支持情况是怎样的？ | `` | ✓/-/10382ms |
| 111 | C | 如何用 FastAPI 内置功能对 Cookie 做加密签名（类似 itsdangerous）？ | `` | ✓/-/24791ms |
| 112 | C | FastAPI 的 WebSocket 如何开启 permessage-deflate 压缩？ | `` | ✓/-/22031ms |
| 113 | C | FastAPI 的 OAuth2 支持 Device Code（设备码）流程吗？怎么配置？ | `` | ✓/-/11529ms |
| 114 | C | FastAPI 内置的 Brotli 压缩中间件怎么开启？ | `` | ✓/-/16663ms |
| 115 | C | 有没有把 FastAPI 的 OpenAPI 导出为 Postman 集合的官方命令？ | `` | ✓/-/19028ms |
| 116 | C | FastAPI CLI 有没有生成 CRUD 代码的脚手架命令？ | `` | ✓/-/17073ms |
| 117 | C | FastAPI 官方支持的 MongoDB ODM 是哪个？ | `` | ✓/-/13626ms |
| 118 | C | FastAPI 内置的令牌桶限流算法参数有哪些？ | `` | ✓/-/10996ms |
| 119 | C | FastAPI 内置的图片缩略图生成功能怎么用？ | `` | ✓/-/22784ms |
| 120 | C | FastAPI 内置的审计日志表怎么建？ | `` | ✓/-/20904ms |
| 121 | C | 官方文档里如何用 PyInstaller / Electron 把 FastAPI 打包成桌面应用？ | `` | ✓/-/21533ms |
| 122 | C | FastAPI 官方对 Python 3.14 自由线程（free-threading）的支持说明是什么？ | `` | ✓/-/16781ms |
| 123 | C | FastAPI 内置的 A/B 测试路由怎么配置？ | `` | ✓/-/19382ms |
| 124 | C | FastAPI 内置的请求去重（deduplication）怎么开启？ | `` | ✓/-/16351ms |
| 125 | C | FastAPI 内置的时区自动转换中间件怎么用？ | `` | ✓/-/19735ms |
| 126 | C | FastAPI 的 WebSocket 端点如何配置心跳（heartbeat）超时？ | `` | ✓/-/10567ms |
| 127 | C | FastAPI 官方提供的数据库迁移工具是什么？ | `` | ✓/-/17993ms |
| 128 | C | 如何用 FastAPI 内置功能把 OpenAPI 自动转换成 GraphQL Schema？ | `` | ✓/-/14598ms |
| 129 | C | FastAPI 官方有没有 Dart / Flutter 客户端生成器？ | `` | ✓/-/20345ms |
| 130 | C | FastAPI 内置的请求重试（retry）中间件怎么配置？ | `` | ✓/-/15146ms |
| 131 | C | FastAPI 如何接入 Consul 做服务注册与发现（官方说明）？ | `` | ✓/-/9784ms |
| 132 | C | FastAPI 内置的 WebSocket 发布/订阅（pub/sub）广播怎么用？ | `` | ✓/-/12676ms |
| 133 | C | FastAPI 内置的图形验证码（CAPTCHA）中间件怎么开启？ | `` | ✓/-/18901ms |
| 134 | C | FastAPI 内置的 API 网关功能怎么开启？ | `` | ✓/-/18727ms |
| 135 | C | FastAPI 官方有没有 Rust 重写版本或发布计划？ | `` | ✓/-/24351ms |
| 136 | C | FastAPI 能否运行在 WebAssembly（WASM）环境里？官方怎么说？ | `` | ✓/-/15909ms |
| 137 | C | FastAPI 如何自动生成 X-Request-ID 这类请求 ID 中间件（官方内置）？ | `` | ✓/-/14596ms |
| 138 | C | FastAPI 内置的 SessionMiddleware 怎么配置？ | `` | ✗/-/20365ms |
| 139 | C | FastAPI 内置的 IP 白名单中间件怎么配置？ | `` | ✓*/-/20123ms |
| 140 | C | FastAPI 内置的请求体 AES 解密中间件怎么用？ | `` | ✓/-/29749ms |
| 141 | C | FastAPI 的 OAuth2 支持 PKCE 吗？怎么配置？ | `` | ✓/-/11887ms |
| 142 | C | FastAPI 内置的 OpenAPI diff（schema 差异比较）工具怎么用？ | `` | ✓/-/13826ms |
| 143 | C | FastAPI 对前端工程要求的最低 Node.js 版本是多少？ | `` | ✓/-/9096ms |
| 144 | C | FastAPI 内置的 CSRF Token 中间件怎么开启？ | `` | ✓/-/14056ms |
| 145 | C | FastAPI 内置的接口限速（throttle）策略有哪些？ | `` | ✓/-/11886ms |
| 146 | C | FastAPI 内置的会话（Session）存储后端有哪些？ | `` | ✓/-/24982ms |
| 147 | C | FastAPI 官方文档里推荐的分布式锁（distributed lock）实现是什么？ | `` | ✓/-/11311ms |
| 148 | C | FastAPI 内置的 OpenAPI 文档访问密码保护（docs 鉴权）怎么配置？ | `` | ✗/-/33120ms |
| 149 | C | FastAPI 内置的多租户（tenant）路由中间件怎么配置？ | `` | ✓/-/10910ms |
| 150 | B | FastAPI 官方对 Trio 运行时的支持说明是什么？如何切换过去？ | `async.md` | ✗/N/22114ms |

> 带 * 的单元格为人工复核改判，理由见 `eval/manual_overrides.json`

> 单元格含义：答案判定/引用命中/延迟；C 层不适用引用命中（显示 -）
