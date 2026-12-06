"""入库流水线：加载/文本 → 切片 → 向量化 → 写向量库 + 元数据。"""
from __future__ import annotations

import hashlib
import time

from app.config import settings
from app.logging_conf import get_logger
from app.repositories.doc_repo import DocRepo
from app.services.chunker import chunk_text
from app.services.embedder import Embedder
from app.services.loader import iter_corpus, load_document
from app.services.vector_store import VectorStore

log = get_logger(__name__)


class IngestService:
    def __init__(self, store: VectorStore | None = None, embedder: Embedder | None = None,
                 repo: DocRepo | None = None):
        self.store = store or VectorStore()
        self.embedder = embedder or Embedder()
        self.repo = repo or DocRepo()

    # ---------- 文件语料 ----------
    def ingest_paths(self, paths: list[str] | None = None, reset: bool = False) -> dict:
        t0 = time.perf_counter()
        if reset:
            self.store.reset()
            self.repo.reset()
        root = settings.corpus_path
        files = [root / p for p in paths] if paths else iter_corpus(root)
        # 展开目录
        expanded = []
        for p in files:
            if p.is_dir():
                expanded.extend(iter_corpus(p))
            elif p.is_file():
                expanded.append(p)
        files = expanded

        n_docs = n_chunks = 0
        docs_out = []
        for path in files:
            doc = load_document(path, root if root in path.parents or path == root else path.parent)
            if not doc or not doc.text:
                continue
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                rel = path.as_posix()
            doc.source = rel
            n = self._write_chunks(
                doc_key=rel,
                title=doc.title,
                text=doc.text,
                source=rel,
                sha1=doc.sha1,
                document_id=None,
                version=1,
                status="published",
                category=path.parent.name or None,
                visibility="authenticated",
            )
            if not n:
                continue
            n_docs += 1
            n_chunks += n
            docs_out.append({"doc_id": rel, "title": doc.title, "source": rel,
                             "n_chunks": n, "chars": doc.chars,
                             "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
            log.info("ingested %s: %d chunks", rel, n)
        return {"documents": n_docs, "chunks": n_chunks,
                "seconds": round(time.perf_counter() - t0, 1), "docs": docs_out}

    # ---------- admin 文档主数据 ----------
    def upsert_text(self, *, document_id: int, title: str, content: str, category: str,
                    status: str, version: int, visibility: str = "authenticated") -> dict:
        doc_key = f"doc-{document_id}"
        if status != "published":
            self.delete_document(document_id)
            return {"document_id": document_id, "doc_id": doc_key, "chunks": 0,
                    "status": status, "deleted": True}
        n = self._write_chunks(
            doc_key=doc_key,
            title=title,
            text=content,
            source=f"admin:{document_id}",
            sha1=hashlib.sha1(content.encode("utf-8")).hexdigest(),
            document_id=document_id,
            version=version,
            status=status,
            category=category,
            visibility=visibility,
        )
        return {"document_id": document_id, "doc_id": doc_key, "chunks": n,
                "status": status, "deleted": False}

    def delete_document(self, document_id: int) -> dict:
        doc_key = f"doc-{document_id}"
        self.store.delete_doc(doc_key)
        self.repo.delete_document(doc_key)
        return {"document_id": document_id, "doc_id": doc_key, "deleted": True}

    # ---------- 共用写入 ----------
    def _write_chunks(self, *, doc_key: str, title: str, text: str, source: str,
                      sha1: str | None, document_id: int | None, version: int,
                      status: str, category: str | None, visibility: str) -> int:
        # 重建前先删旧切片，保证同一 document_id 不会残留旧版本
        self.store.delete_doc(doc_key)
        chunks = chunk_text(doc_key, title, text)
        if not chunks:
            self.repo.delete_document(doc_key)
            return 0

        ids = [f"{doc_key}::{c.ordinal}" for c in chunks]
        texts = [f"{c.title}\n{c.text}" for c in chunks]
        metas = []
        for c in chunks:
            meta = {
                "doc_id": doc_key,
                "title": c.title,
                "ordinal": c.ordinal,
                "version": version,
                "status": status,
                "visibility": visibility,
            }
            if document_id is not None:
                meta["document_id"] = document_id
            if category:
                meta["category"] = category
            metas.append(meta)
        vectors = self.embedder.embed(texts)
        self.store.add(ids, vectors, texts, metas)
        self.repo.upsert_document(
            doc_key, title, source, len(chunks), len(text), sha1,
            document_id=document_id, version=version, status=status,
            category=category, visibility=visibility,
        )
        return len(chunks)
