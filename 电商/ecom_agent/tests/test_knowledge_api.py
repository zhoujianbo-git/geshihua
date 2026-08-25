"""知识库接口测试：documents 列表/上传/删除/检索

用 tmp 目录隔离知识库，mock KnowledgeDB 与 Retriever 避免真 chromadb/embedding。
"""
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import gateway.knowledge_api as kapi
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(kapi.router)
    return app


def _mock_db(counts=None, deleted=0):
    db = MagicMock()
    db.count_by_source.return_value = counts or {}
    db.delete_by_source.return_value = deleted
    db.add_documents = AsyncMock(return_value=1)
    return db


def test_list_documents(tmp_path, monkeypatch):
    monkeypatch.setattr(kapi, "STORAGE_KNOWLEDGE_DIR", tmp_path)
    (tmp_path / "faq.md").write_text("# 常见问题\n退款怎么操作\n\n支持7天退款", encoding="utf-8")
    (tmp_path / "shipping.md").write_text("# 物流\n3天到货", encoding="utf-8")
    monkeypatch.setattr(kapi, "_db", lambda: _mock_db({"faq.md": 2, "shipping.md": 1}))

    client = TestClient(_app())
    r = client.get("/api/knowledge/documents")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 2

    faq = next(i for i in items if i["fileName"] == "faq.md")
    assert faq["title"] == "常见问题"
    assert faq["category"] == "常见问题"
    assert faq["chunks"] == 2
    assert faq["consumers"] == ["客服", "售后"]
    assert "updatedAt" in faq
    assert faq["size"] > 0
    assert "退款" in faq["description"]


def test_search_returns_results(monkeypatch):
    async def _fake_pipeline(self, query, **kw):
        return [{"content": "退款7天", "source": "faq.md", "score": 0.9, "rerank_score": 0.95}]

    monkeypatch.setattr("tools.rag.retriever.Retriever.search_pipeline", _fake_pipeline)
    client = TestClient(_app())
    r = client.post("/api/knowledge/search", json={"query": "退款"})
    assert r.status_code == 200
    data = r.json()
    assert data["query"] == "退款"
    assert len(data["results"]) == 1
    assert data["results"][0]["source"] == "faq.md"
    assert data["results"][0]["score"] == 0.95


def test_search_empty_query():
    client = TestClient(_app())
    r = client.post("/api/knowledge/search", json={"query": "  "})
    assert r.status_code == 200
    assert r.json()["results"] == []


def test_delete_document(tmp_path, monkeypatch):
    monkeypatch.setattr(kapi, "STORAGE_KNOWLEDGE_DIR", tmp_path)
    f = tmp_path / "old.md"
    f.write_text("# old", encoding="utf-8")
    monkeypatch.setattr(kapi, "_db", lambda: _mock_db(deleted=1))
    monkeypatch.setattr(kapi, "_rebuild_bm25", lambda: None)

    client = TestClient(_app())
    r = client.delete("/api/knowledge/documents/old.md")
    assert r.status_code == 200
    assert r.json()["deleted"] is True
    assert not f.exists()


def test_delete_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(kapi, "STORAGE_KNOWLEDGE_DIR", tmp_path)
    client = TestClient(_app())
    r = client.delete("/api/knowledge/documents/nope.md")
    assert r.status_code == 404


def test_upload_txt(tmp_path, monkeypatch):
    monkeypatch.setattr(kapi, "STORAGE_KNOWLEDGE_DIR", tmp_path)
    db = _mock_db()
    monkeypatch.setattr(kapi, "_db", lambda: db)
    monkeypatch.setattr(kapi, "_rebuild_bm25", lambda: None)

    client = TestClient(_app())
    r = client.post(
        "/api/knowledge/documents",
        files={"file": ("note.md", b"# \xe7\xac\x94\xe8\xae\xb0\n\xe5\x86\x85\xe5\xae\xb9", "text/markdown")},
    )
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["fileName"] == "note.md"
    assert (tmp_path / "note.md").exists()


def test_upload_reject_bad_ext(tmp_path, monkeypatch):
    monkeypatch.setattr(kapi, "STORAGE_KNOWLEDGE_DIR", tmp_path)
    client = TestClient(_app())
    r = client.post(
        "/api/knowledge/documents",
        files={"file": ("bad.exe", b"MZ", "application/octet-stream")},
    )
    assert r.status_code == 400
