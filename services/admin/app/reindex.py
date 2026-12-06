"""重建 admin 文档在 RAG 中的索引。

用法（RAG 已启动）：
    cd services/admin
    python -m app.reindex
"""
from __future__ import annotations

from app.db import SessionLocal, init_db
from app.services.document_service import DocumentService


def main() -> None:
    init_db()
    with SessionLocal() as db:
        result = DocumentService(db).reindex_all()
    print("索引重建完成。")
    print(f"  total={result.total} indexed={result.indexed} "
          f"removed={result.removed} failed={result.failed}")


if __name__ == "__main__":
    main()
