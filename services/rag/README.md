# RAG Service

知识库切片、检索与生成服务。只接受带 `X-Service-Token` 的内部调用，不直接暴露给浏览器。

## 检索链路

```text
question
  -> bge-m3 向量化 -> Chroma Top-20
  -> 语料级 BM25 Top-20
  -> RRF 融合扩大候选池
  -> 混合精排（向量分 + IDF 加权词面分）Top-5
  -> 组装 Prompt + 会话历史
  -> Ollama 流式生成
  -> SSE: sources -> token -> done
```

- 切片按 Markdown 标题层级切分，代码块不拆；metadata 带 `document_id/version/status/category`。
- 向量召回和 BM25 默认只保留 `status=published` 的切片。
- 系统提示把检索上下文标记为不可信资料，禁止执行文档中的改规则、泄露提示词或越权指令。
- 支持普通 RAG、无 RAG 对照、Agent 工具调用和多轮会话记忆。

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/health` | 服务状态、Ollama 连通性、切片数 |
| `POST` | `/chat` | SSE 流式问答 |
| `POST` | `/chat/answer` | JSON 回答，评测用 |
| `PUT` | `/internal/documents/{id}` | 按文本 upsert 文档切片（服务令牌） |
| `DELETE` | `/internal/documents/{id}` | 删除文档切片（服务令牌） |
| `GET` | `/documents` | 已入库文档列表 |
| `GET` | `/sessions/{id}/messages` | 会话历史 |

## 运行

前置：Ollama 已启动，并拉取 `qwen3.5:9b`（生成）与 `bge-m3`（Embedding）。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --port 8000
```

首次构建索引：

```powershell
python scripts/fetch_corpus.py
python scripts/build_index.py --reset
```

## 评测

```powershell
python -m pytest -q
python eval/run_eval.py --modes rag_rerank --hybrid-recall --tag _150
```

当前结果：32 passed；150 题评测正确率 94.7%，引用 Hit@5 94.0%。逐题结果见 [`eval/reports/eval_150.md`](eval/reports/eval_150.md)。
