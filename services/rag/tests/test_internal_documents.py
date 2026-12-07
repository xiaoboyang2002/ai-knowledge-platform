"""文档同步：admin -> rag 内部文档同步与 published 过滤。"""
from __future__ import annotations

import os

os.environ["RAG_SERVICE_TOKEN"] = "test-rag-token"

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.routers import deps
from app.services.bm25_index import BM25Index
from app.services.ingest import IngestService
from app.services.retriever import Retriever
from app.services.vector_store import SearchHit


class FakeIngest:
    def __init__(self):
        self.upserts = []
        self.deletes = []

    def upsert_text(self, **kwargs):
        self.upserts.append(kwargs)
        if kwargs["status"] != "published":
            return {"document_id": kwargs["document_id"], "doc_id": f"doc-{kwargs['document_id']}",
                    "chunks": 0, "status": kwargs["status"], "deleted": True}
        return {"document_id": kwargs["document_id"], "doc_id": f"doc-{kwargs['document_id']}",
                "chunks": 3, "status": kwargs["status"], "deleted": False}

    def delete_document(self, document_id):
        self.deletes.append(document_id)
        return {"document_id": document_id, "doc_id": f"doc-{document_id}", "deleted": True}


@pytest.fixture
def fake_ingest(monkeypatch):
    fake = FakeIngest()
    monkeypatch.setattr(deps, "get_ingest", lambda: fake)
    return fake


@pytest.fixture
def auth_client():
    client = TestClient(app)
    client.headers.update({"X-Service-Token": settings.rag_service_token})
    return client


@pytest.fixture(autouse=True)
def _no_hybrid():
    saved = settings.hybrid_recall
    settings.hybrid_recall = False
    yield
    settings.hybrid_recall = saved


def _body(document_id=7, status="published"):
    return {
        "document_id": document_id,
        "title": "平台文档",
        "content": "这是平台文档正文，包含 FastAPI。",
        "category": "guide",
        "status": status,
        "version": 2,
        "visibility": "authenticated",
    }


def test_internal_upsert_requires_service_token(fake_ingest):
    raw = TestClient(app)
    r = raw.put("/internal/documents/7", json=_body())
    assert r.status_code == 401


def test_internal_upsert_and_delete(auth_client, fake_ingest):
    r = auth_client.put("/internal/documents/7", json=_body())
    assert r.status_code == 200, r.text
    assert r.json()["document_id"] == 7
    assert fake_ingest.upserts[0]["version"] == 2
    assert fake_ingest.upserts[0]["document_id"] == 7

    d = auth_client.delete("/internal/documents/7")
    assert d.status_code == 200
    assert fake_ingest.deletes == [7]


def test_internal_document_id_mismatch(auth_client, fake_ingest):
    r = auth_client.put("/internal/documents/8", json=_body(document_id=7))
    assert r.status_code == 422


class _Embedder:
    def embed(self, texts):
        return [[0.1, 0.2] for _ in texts]


class _Store:
    def __init__(self):
        self.added = []
        self.deleted = []

    def delete_doc(self, doc_id):
        self.deleted.append(doc_id)

    def add(self, ids, vectors, texts, metas):
        self.added.append((ids, vectors, texts, metas))


class _Repo:
    def __init__(self):
        self.upserts = []
        self.deletes = []

    def upsert_document(self, *args, **kwargs):
        self.upserts.append((args, kwargs))

    def delete_document(self, doc_id):
        self.deletes.append(doc_id)


def test_upsert_text_writes_p2_metadata():
    store, repo = _Store(), _Repo()
    service = IngestService(store=store, embedder=_Embedder(), repo=repo)
    result = service.upsert_text(
        document_id=42, title="平台文档", content="第一段。\n\n第二段。",
        category="guide", status="published", version=3, visibility="authenticated",
    )
    assert result["chunks"] > 0
    metas = store.added[0][3]
    assert metas[0]["document_id"] == 42
    assert metas[0]["version"] == 3
    assert metas[0]["status"] == "published"
    assert metas[0]["category"] == "guide"
    assert metas[0]["visibility"] == "authenticated"
    assert repo.upserts[0][1]["document_id"] == 42


class _FilterStore:
    revision = 1

    def query(self, embedding, n, where=None):
        return [
            SearchHit("doc-1::0", "doc-1", "已发布", "published text", 0.9, status="published", document_id=1),
            SearchHit("doc-2::0", "doc-2", "草稿", "draft secret", 0.8, status="draft", document_id=2),
        ]

    def scores_for(self, embedding, ids):
        return {}


class _FilterEmbedder:
    def embed_one(self, query):
        return [0.1, 0.2]


class _NoReranker:
    mode = "none"


class _FakeBM25:
    def search(self, query, k=20, doc_id=None):
        return [SearchHit("doc-2::0", "doc-2", "草稿", "draft secret", 0.7, status="draft")]


def test_retriever_filters_draft_from_vector_and_bm25():
    retriever = Retriever(
        store=_FilterStore(), embedder=_FilterEmbedder(),
        reranker=_NoReranker(), bm25=_FakeBM25(),
    )
    hits = retriever.retrieve("secret", top_k=5, rerank=False)
    assert [h.doc_id for h in hits] == ["doc-1"]


class _BM25Collection:
    def get(self, include=None):
        return {
            "ids": ["a", "b"],
            "documents": ["published fastapi", "draft secret"],
            "metadatas": [
                {"doc_id": "doc-1", "title": "已发布", "status": "published"},
                {"doc_id": "doc-2", "title": "草稿", "status": "draft"},
            ],
        }


class _BM25Store:
    revision = 1
    collection = _BM25Collection()

    def count(self):
        return 2


def test_bm25_filters_draft():
    index = BM25Index(_BM25Store())
    hits = index.search("secret", k=10)
    assert all(h.status == "published" for h in hits)
    assert all(h.doc_id != "doc-2" for h in hits)
