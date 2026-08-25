"""RAG 集成测试：真实调用 bbgate API（Embedding / Rerank / LLM）。

标记为 integration，默认不跑（pytest -m "not integration"）。
需要网络 + .env 配置了 API key。
运行：pytest -m integration tests/test_rag_integration.py
"""
import re

import pytest

pytestmark = pytest.mark.integration


class TestEmbedder:
    def test_embed_texts(self):
        from app.core.rag.pipeline.embedder import get_embedder

        emb = get_embedder()
        vecs = emb.embed_texts(["如何申请退款", "音箱如何连接"])
        assert len(vecs) == 2
        assert len(vecs[0]) > 100
        assert all(isinstance(x, float) for x in vecs[0])


class TestRetriever:
    def test_hybrid_retrieve_structure(self):
        from app.core.rag.retrieval.retriever import hybrid_retrieve

        res = hybrid_retrieve("如何申请退款？", top_k=5)
        assert len(res) == 5
        assert all(r.chunk_id and r.doc_title and r.content for r in res)
        # RRF 分数降序
        assert res[0].score >= res[-1].score


class TestReranker:
    def test_rerank_descending(self):
        from app.core.rag.retrieval.reranker import get_reranker
        from app.core.rag.retrieval.retriever import hybrid_retrieve

        res = hybrid_retrieve("如何申请退款？", top_k=8)
        ranked = get_reranker().rerank("如何申请退款？", res, top_n=3)
        assert len(ranked) == 3
        assert ranked[0][1] >= ranked[-1][1]


class TestAsk:
    def test_answer_with_citation(self):
        from app.core.rag.rag_service import ask

        r = ask("如何申请退款？")
        assert r.answer.content
        assert not r.answer.is_refused
        assert len(r.answer.citations) > 0
        assert re.search(r"\[来源:", r.answer.content)
        assert 0 < r.answer.confidence <= 1

    def test_refusal_for_out_of_kb(self):
        from app.core.rag.rag_service import ask

        r = ask("公司股票代码是多少？")
        assert r.answer.is_refused

    def test_citation_matches_retrieved(self):
        from app.core.rag.rag_service import ask

        r = ask("门锁电池没电了怎么办？")
        assert not r.answer.is_refused
        if r.answer.citations:
            cids = {c.chunk_id for c in r.retrieved}
            assert all(cit.chunk_id in cids for cit in r.answer.citations)
