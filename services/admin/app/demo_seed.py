"""P6 演示数据入口：幂等写入演示账号/文档，并重建已发布文档索引。

用法（admin 服务目录，rag 已启动）：
    python -m app.demo_seed

与 `python -m app.seed` 的区别：本脚本会在 seed 后调用一次全量 reindex，
确保 20 篇已发布文档都进入 Chroma，适合演示前一键准备。
"""
from __future__ import annotations

from app.db import SessionLocal
from app.seed import seed
from app.services.document_service import DocumentService


def main() -> None:
    seed()
    with SessionLocal() as db:
        result = DocumentService(db).reindex_all()
    print(
        "索引完成："
        f"total={result.total} indexed={result.indexed} "
        f"removed={result.removed} failed={result.failed}"
    )
    if result.failed:
        raise SystemExit("存在索引失败，请确认 rag 已启动后重跑 python -m app.demo_seed")


if __name__ == "__main__":
    main()
