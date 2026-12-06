from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path


def call(method: str, url: str, data: dict | None = None, headers: dict | None = None, timeout: float = 20.0):
    body = None
    request_headers = dict(headers or {})
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        request_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    request = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read().decode("utf-8", errors="replace")
            return response.status, payload, (time.perf_counter() - started) * 1000
    except urllib.error.HTTPError as exc:
        payload = exc.read().decode("utf-8", errors="replace")
        return exc.code, payload, (time.perf_counter() - started) * 1000
    except Exception as exc:  # noqa: BLE001
        return None, str(exc), (time.perf_counter() - started) * 1000


def check_project(name: str, base: str, checks: list[tuple[str, str]], headers: dict | None = None):
    rows = []
    for label, path in checks:
        status, payload, latency = call("GET", f"{base}{path}", headers=headers)
        ok = status is not None and 200 <= status < 300
        rows.append((label, status, latency, ok, payload))
    return name, base, rows


def check_rbac(base: str):
    rows = []
    status, payload, latency = call("GET", f"{base}/api/health")
    rows.append(("健康检查", status, latency, status == 200, payload))

    status, payload, latency = call(
        "POST",
        f"{base}/api/auth/login",
        data={"username": "admin", "password": "admin123"},
    )
    ok = status == 200
    rows.append(("管理员登录", status, latency, ok, payload))
    token = ""
    if ok:
        try:
            token = json.loads(payload)["access_token"]
        except (KeyError, json.JSONDecodeError):
            ok = False
    auth = {"Authorization": f"Bearer {token}"} if token else {}

    status, payload, latency = call("GET", f"{base}/api/documents?page=1&page_size=5", headers=auth)
    rows.append(("文档分页查询", status, latency, status == 200, payload))
    return "项目三 RBAC", base, rows


def main() -> int:
    parser = argparse.ArgumentParser(description="项目一/二/三自动化评测")
    parser.add_argument("--rag", default="http://127.0.0.1:8000")
    parser.add_argument("--chat", default="http://127.0.0.1:8100")
    parser.add_argument("--rbac", default="http://127.0.0.1:8200")
    args = parser.parse_args()

    results = [
        check_project("项目一 RAG", args.rag, [("健康检查", "/health")]),
        check_project("项目二 AI Chat", args.chat, [("健康检查", "/api/health"), ("元信息", "/api/meta")]),
        check_rbac(args.rbac),
    ]

    lines = [
        "# 三项目自动化评测报告",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "| 项目 | 检查项 | HTTP | 耗时(ms) | 结果 |",
        "|---|---|---:|---:|---|",
    ]
    defects = []
    for name, base, rows in results:
        for label, status, latency, ok, payload in rows:
            lines.append(f"| {name} | {label} | {status or '-'} | {latency:.0f} | {'PASS' if ok else 'FAIL'} |")
            if not ok:
                defects.append(f"- {name} `{base}` / {label}: {str(payload)[:200]}")

    lines += ["", "## 缺陷清单", ""]
    lines += defects or ["- 无（本次检查全部通过）"]
    lines += [
        "",
        "## 说明",
        "",
        "- 本脚本只做接口级冒烟与延迟采样，不替代项目一 150 题评测和项目二 E2E。",
        "- 需要三个服务已启动；未启动的项目会被记为 FAIL。",
    ]

    output = Path(__file__).resolve().parents[1] / "reports" / "project_eval.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(output.read_text(encoding="utf-8"))
    return 1 if defects else 0


if __name__ == "__main__":
    raise SystemExit(main())
