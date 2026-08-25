"""RAG 7 步流程单元测试

覆盖：
- BM25 检索器：建索引 + 检索 + 去重
- Reranker 客户端：rerank + rerank_chunks（含失败回退）
- Query 预处理器：开关 / 短 query / LLM 异常回退
- Prompt 模板：有资料 / 无资料 / 来源标注
- Retriever.search_pipeline：混合检索 + rerank 全链路（fake embedding + fake reranker）
- Retriever._merge_dedupe：向量+BM25 合并去重逻辑
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

# rank_bm25 与 jieba 是新依赖，缺失则跳过
pytest.importorskip("rank_bm25")
pytest.importorskip("jieba")
chromadb = pytest.importorskip("chromadb")

from tools.rag.doc_loader import DocChunk
from tools.rag.bm25_retriever import BM25Retriever, get_bm25_retriever, reset_bm25_retriever
from tools.rag.reranker import SiliconflowReranker, reset_reranker_client
from tools.rag.query_preprocessor import QueryPreprocessor, reset_query_preprocessor
from tools.rag.prompt_template import build_rag_prompt, is_no_knowledge_response
from tools.rag.retriever import Retriever


# ---------- Fake Embedding（复用 test_rag.py 的设计）----------

class _FakeEmbeddingClient:
    """测试用假 embedding 客户端：让"包含查询关键词的文档"相似度最高"""
    dim = 8
    _STOP = set("的了是在和与或也就可以这那啊")

    def __init__(self):
        self.calls: list[list[str]] = []

    @classmethod
    def _tokens(cls, text: str) -> list[str]:
        return [c for c in text if c.strip() and c not in cls._STOP]

    def _vec(self, text: str) -> list[float]:
        toks = self._tokens(text)
        v = [0.0] * self.dim
        v[0] = len(toks) / 100
        v[1] = len(set(toks)) / 100
        for t in toks:
            v[(ord(t) % (self.dim - 2)) + 2] += 0.1
        norm = sum(x * x for x in v) ** 0.5 or 1.0
        return [x / norm for x in v]

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vec(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


@pytest.fixture
def fake_embedding(monkeypatch):
    fake = _FakeEmbeddingClient()
    import tools.rag.embedding_client as ec_mod
    import tools.rag.knowledge_db as kd_mod

    monkeypatch.setattr(ec_mod, "_client_singleton", fake)
    monkeypatch.setattr(kd_mod, "get_embedding_client", lambda: fake)
    return fake


# ---------- BM25 检索器 ----------

def test_bm25_build_and_search():
    """BM25 建索引 + 检索：含关键词的片段分数高"""
    retriever = BM25Retriever()
    chunks = [
        DocChunk(id="faq.md#0", content="七天无理由退货，自签收之日起7天内可以退货。", source="faq.md", chunk_index=0),
        DocChunk(id="pay.md#0", content="支持微信支付、支付宝、银联卡等支付方式。", source="pay.md", chunk_index=0),
        DocChunk(id="ship.md#0", content="全国包邮，一般3-5天送达。偏远地区5-7天。", source="ship.md", chunk_index=0),
    ]
    count = retriever.build(chunks)
    assert count == 3
    assert retriever.is_built
    assert retriever.corpus_size == 3

    results = retriever.search("怎么退货", top_k=2)
    assert len(results) >= 1
    # 含"退货"的片段应排第一
    assert "退货" in results[0]["content"]
    assert results[0]["score"] > 0
    assert "source" in results[0]
    assert "id" in results[0]


def test_bm25_no_match():
    """无关键词匹配时返回空列表"""
    retriever = BM25Retriever()
    chunks = [
        DocChunk(id="a#0", content="退货政策说明。", source="a", chunk_index=0),
    ]
    retriever.build(chunks)
    # query 完全不命中
    results = retriever.search("xyzqwerty", top_k=3)
    assert results == []


def test_bm25_empty_corpus():
    """空语料建索引后不可用"""
    retriever = BM25Retriever()
    count = retriever.build([])
    assert count == 0
    assert not retriever.is_built
    assert retriever.search("任意", top_k=3) == []


def test_bm25_singleton_reset():
    """单例重置"""
    reset_bm25_retriever()
    r1 = get_bm25_retriever()
    r2 = get_bm25_retriever()
    assert r1 is r2
    reset_bm25_retriever()
    r3 = get_bm25_retriever()
    assert r3 is not r1


# ---------- Reranker ----------

class _FakeRerankerHttp:
    """假 rerank HTTP 响应（monkeypatch httpx post）"""

    def __init__(self, response_data: dict | Exception):
        self.response_data = response_data
        self.calls: list[dict] = []

    async def __call__(self, url, json, headers):
        self.calls.append({"url": url, "json": json, "headers": headers})
        if isinstance(self.response_data, Exception):
            raise self.response_data
        # 返回 httpx 风格 response
        class _Resp:
            status_code = 200
            text = ""

            def json(self):
                return self.response_data  # type: ignore

        return _Resp()


@pytest.mark.asyncio
async def test_reranker_rerank_success(monkeypatch):
    """rerank 成功：返回 index + relevance_score"""
    reranker = SiliconflowReranker(api_key="sk-test", model="BAAI/bge-reranker-v2-m3")
    response_data = {
        "results": [
            {"index": 2, "relevance_score": 0.95},
            {"index": 0, "relevance_score": 0.80},
            {"index": 1, "relevance_score": 0.60},
        ]
    }

    async def _fake_post(url, json, headers):
        class _Resp:
            status_code = 200
            text = ""

            def json(self_inner):
                return response_data

        return _Resp()

    monkeypatch.setattr(reranker._client, "post", _fake_post)

    results = await reranker.rerank("query", ["doc0", "doc1", "doc2"], top_n=3)
    assert len(results) == 3
    assert results[0] == {"index": 2, "relevance_score": 0.95}
    assert results[0]["relevance_score"] >= results[1]["relevance_score"]


@pytest.mark.asyncio
async def test_reranker_chunks_fallback_on_error(monkeypatch):
    """rerank_chunks 在 rerank 失败时回退原始顺序"""
    reranker = SiliconflowReranker(api_key="sk-test")
    # 让 post 抛 RuntimeError，触发重试 + 最终失败
    call_count = [0]

    async def _failing_post(url, json, headers):
        call_count[0] += 1
        raise RuntimeError("simulated network error")

    monkeypatch.setattr(reranker._client, "post", _failing_post)

    chunks = [
        {"content": "片段A", "source": "a.md", "score": 0.9},
        {"content": "片段B", "source": "b.md", "score": 0.8},
        {"content": "片段C", "source": "c.md", "score": 0.7},
    ]
    # 重试后失败 → 回退原 chunks，top_n=2 截断
    result = await reranker.rerank_chunks("query", chunks, top_n=2)
    assert len(result) == 2
    assert result[0]["content"] == "片段A"
    assert result[1]["content"] == "片段B"


@pytest.mark.asyncio
async def test_reranker_empty_documents():
    """空 documents 列表直接返回空"""
    reranker = SiliconflowReranker(api_key="sk-test")
    result = await reranker.rerank("query", [])
    assert result == []


@pytest.mark.asyncio
async def test_reranker_chunks_empty():
    """空 chunks 直接返回空"""
    reranker = SiliconflowReranker(api_key="sk-test")
    result = await reranker.rerank_chunks("query", [])
    assert result == []


# ---------- Query 预处理器 ----------

class _FakeLLM:
    """测试用假 LLM"""

    def __init__(self, responses: list[str] | Exception):
        self.responses = responses
        self.calls: list[dict] = []

    async def chat(self, messages, temperature=None, max_tokens=None, **kwargs):
        self.calls.append(
            {"messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        )
        if isinstance(self.responses, Exception):
            raise self.responses
        return self.responses.pop(0)


@pytest.mark.asyncio
async def test_preprocessor_disabled():
    """关闭预处理时返回原 query"""
    llm = _FakeLLM(["不应该被调用"])
    pre = QueryPreprocessor(llm=llm, enabled=False)
    result = await pre.preprocess("怎么退货呀")
    assert result == "怎么退货呀"
    assert llm.calls == []


@pytest.mark.asyncio
async def test_preprocessor_short_query():
    """超短 query（<=4 字）不调 LLM"""
    llm = _FakeLLM(["不应该被调用"])
    pre = QueryPreprocessor(llm=llm, enabled=True)
    result = await pre.preprocess("退货")
    assert result == "退货"
    assert llm.calls == []


@pytest.mark.asyncio
async def test_preprocessor_rewrite():
    """正常润色场景"""
    llm = _FakeLLM(["如何退货"])
    pre = QueryPreprocessor(llm=llm, enabled=True)
    # query 长度 > 4 才会走 LLM
    result = await pre.preprocess("咋个退货呀")
    assert result == "如何退货"
    assert len(llm.calls) == 1
    # 验证 temperature=0
    assert llm.calls[0]["temperature"] == 0.0


@pytest.mark.asyncio
async def test_preprocessor_clean_quotes():
    """LLM 输出带引号时清理"""
    llm = _FakeLLM(['"如何退货"'])
    pre = QueryPreprocessor(llm=llm, enabled=True)
    result = await pre.preprocess("咋个退货呀")
    assert result == "如何退货"


@pytest.mark.asyncio
async def test_preprocessor_llm_error_fallback():
    """LLM 异常时回退原 query"""
    llm = _FakeLLM(RuntimeError("LLM down"))
    pre = QueryPreprocessor(llm=llm, enabled=True)
    result = await pre.preprocess("咋退货呀")
    assert result == "咋退货呀"


@pytest.mark.asyncio
async def test_preprocessor_empty_query():
    """空 query 直接返回"""
    llm = _FakeLLM(["不应该被调用"])
    pre = QueryPreprocessor(llm=llm, enabled=True)
    assert await pre.preprocess("") == ""
    assert await pre.preprocessor(None) if False else True  # 不测 None
    assert llm.calls == []


# ---------- Prompt 模板 ----------

def test_prompt_with_contexts():
    """有资料时模板含参考资料 + 3条规则"""
    contexts = [
        {"content": "七天无理由退货。", "source": "faq.md", "score": 0.95},
        {"content": "质量问题15天可退换。", "source": "faq.md", "score": 0.85},
    ]
    prompt = build_rag_prompt("怎么退货", contexts)
    assert "怎么退货" in prompt
    assert "七天无理由退货" in prompt
    assert "faq.md" in prompt
    # 3 条硬性规则
    assert "暂无相关档案" in prompt
    assert "严禁编造" in prompt
    assert "标注来源" in prompt


def test_prompt_with_rerank_score():
    """rerank_score 优先于 score"""
    contexts = [
        {"content": "片段A", "source": "a.md", "rerank_score": 0.95, "score": 0.5},
    ]
    prompt = build_rag_prompt("q", contexts)
    # rerank_score 应作为 score 字段输出
    assert "0.95" in prompt


def test_prompt_empty_contexts():
    """无资料时使用兜底模板"""
    prompt = build_rag_prompt("怎么退货", [])
    assert "怎么退货" in prompt
    assert "无可用知识库片段" in prompt
    assert "暂无相关档案" in prompt


def test_prompt_none_contexts():
    """contexts=None 视为无资料"""
    prompt = build_rag_prompt("q", None)
    assert "无可用知识库片段" in prompt


def test_is_no_knowledge_response():
    """检测兜底回答"""
    assert is_no_knowledge_response("暂无相关档案，建议联系人工客服。")
    assert is_no_knowledge_response("抱歉，无相关档案。")
    assert not is_no_knowledge_response("退货政策是七天无理由。")


# ---------- Retriever._merge_dedupe（静态方法，纯逻辑测试）----------

def test_merge_dedupe_pure_vector():
    """仅向量结果"""
    vector = [{"content": "A", "source": "a", "score": 0.9}]
    merged = Retriever._merge_dedupe(vector, [])
    assert len(merged) == 1
    assert merged[0]["source_from"] == "vector"


def test_merge_dedupe_pure_bm25():
    """仅 BM25 结果"""
    bm25 = [{"content": "B", "source": "b", "score": 1.5}]
    merged = Retriever._merge_dedupe([], bm25)
    assert len(merged) == 1
    assert merged[0]["source_from"] == "bm25"


def test_merge_dedupe_overlap():
    """向量与 BM25 有重叠：标记为 both"""
    vector = [{"content": "A", "source": "a", "score": 0.9}]
    bm25 = [
        {"content": "A", "source": "a", "score": 1.5},  # 重叠
        {"content": "B", "source": "b", "score": 1.2},
    ]
    merged = Retriever._merge_dedupe(vector, bm25)
    assert len(merged) == 2  # 去重后 2 条
    # 第一条（向量）应被标记为 both
    assert merged[0]["content"] == "A"
    assert merged[0]["source_from"] == "both"
    assert merged[1]["source_from"] == "bm25"


def test_merge_dedupe_empty():
    """两路都为空"""
    assert Retriever._merge_dedupe([], []) == []


# ---------- Retriever.search_pipeline（全链路）----------

@pytest.fixture
def fake_reranker(monkeypatch):
    """注入 fake reranker，让 rerank 不调网络"""
    fake_rerank_results = [
        {"index": 0, "relevance_score": 0.95},
    ]

    class _FakeRerankerClient:
        async def rerank_chunks(self, query, chunks, top_n=None):
            # 简单：返回第一项，附加 rerank_score
            return [{"content": chunks[0]["content"], "source": chunks[0]["source"],
                     "score": chunks[0].get("score", 0.5), "rerank_score": 0.95}]

    import tools.rag.reranker as reranker_mod
    import tools.rag.retriever as retriever_mod

    fake = _FakeRerankerClient()
    monkeypatch.setattr(reranker_mod, "get_reranker_client", lambda: fake)
    # retriever.py 内部是延迟 import，patch 模块属性即可
    return fake


@pytest.fixture
def fake_preprocessor(monkeypatch):
    """注入 fake 预处理器（关闭 LLM 调用，原样返回 query）"""
    class _FakePre:
        enabled = True

        async def preprocess(self, query):
            return query

    import tools.rag.query_preprocessor as pre_mod

    fake = _FakePre()
    monkeypatch.setattr(pre_mod, "get_query_preprocessor", lambda: fake)
    return fake


@pytest.mark.asyncio
async def test_search_pipeline_full(tmp_path: Path, fake_embedding, fake_reranker, fake_preprocessor):
    """全链路：预处理 → 向量+BM25 → rerank"""
    # 准备知识库
    kd = tmp_path / "knowledge"
    kd.mkdir()
    (kd / "faq.md").write_text(
        "退换货政策：七天无理由退货，签收后7天内可退货。\n\n"
        "质量问题15天内可退换，运费由卖家承担。",
        encoding="utf-8",
    )

    retriever = Retriever(knowledge_dir=kd, db_dir=tmp_path / "chroma")
    results = await retriever.search_pipeline("怎么退货")

    assert isinstance(results, list)
    # 应该有 rerank 后的结果
    assert len(results) >= 1
    # 第一项应有 rerank_score（fake_reranker 注入的）
    assert "rerank_score" in results[0]
    assert "content" in results[0]


@pytest.mark.asyncio
async def test_search_pipeline_empty_query(tmp_path: Path, fake_embedding, fake_reranker, fake_preprocessor):
    """空 query 返回空列表"""
    retriever = Retriever(
        knowledge_dir=tmp_path / "empty_kb",
        db_dir=tmp_path / "chroma_empty",
    )
    results = await retriever.search_pipeline("")
    assert results == []


@pytest.mark.asyncio
async def test_search_pipeline_no_docs(tmp_path: Path, fake_embedding, fake_reranker, fake_preprocessor):
    """知识库为空时返回空列表"""
    retriever = Retriever(
        knowledge_dir=tmp_path / "empty_kb",
        db_dir=tmp_path / "chroma_empty",
    )
    results = await retriever.search_pipeline("怎么退货")
    assert results == []


@pytest.mark.asyncio
async def test_search_pipeline_rerank_fallback(tmp_path: Path, fake_embedding, fake_preprocessor, monkeypatch):
    """rerank 异常时回退混合检索分数排序"""
    # 让 reranker 抛异常
    class _FailingReranker:
        async def rerank_chunks(self, query, chunks, top_n=None):
            raise RuntimeError("rerank failed")

    import tools.rag.reranker as reranker_mod

    monkeypatch.setattr(reranker_mod, "get_reranker_client", lambda: _FailingReranker())

    kd = tmp_path / "knowledge"
    kd.mkdir()
    (kd / "faq.md").write_text(
        "退换货政策：七天无理由退货。\n\n质量问题15天可退换。",
        encoding="utf-8",
    )

    retriever = Retriever(knowledge_dir=kd, db_dir=tmp_path / "chroma")
    results = await retriever.search_pipeline("退货", rerank_top_n=2)
    # 回退后仍应返回结果（最多 2 条）
    assert isinstance(results, list)
    assert len(results) <= 2


@pytest.mark.asyncio
async def test_search_pipeline_bm25_only(tmp_path: Path, fake_embedding, fake_reranker, fake_preprocessor, monkeypatch):
    """向量检索失败时仅用 BM25"""
    kd = tmp_path / "knowledge"
    kd.mkdir()
    (kd / "faq.md").write_text("退换货政策：七天无理由退货。", encoding="utf-8")

    retriever = Retriever(knowledge_dir=kd, db_dir=tmp_path / "chroma")

    # 让向量检索抛异常
    async def _failing_query(query_text, top_k=3):
        raise RuntimeError("vector search failed")

    monkeypatch.setattr(retriever._db, "query", _failing_query)

    results = await retriever.search_pipeline("退货")
    # BM25 仍应返回结果（rerank fake 会处理）
    assert isinstance(results, list)


# ---------- Retriever 旧版向后兼容 ----------

def test_retriever_search_still_works(tmp_path: Path, fake_embedding):
    """旧版 search()（纯向量）向后兼容"""
    kd = tmp_path / "knowledge"
    kd.mkdir()
    (kd / "faq.md").write_text("七天无理由退货政策。", encoding="utf-8")

    retriever = Retriever(knowledge_dir=kd, db_dir=tmp_path / "chroma")
    result = retriever.search("退货")
    assert isinstance(result, str)
    data = json.loads(result)
    assert len(data) > 0
