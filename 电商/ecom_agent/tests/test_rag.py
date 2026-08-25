"""RAG 检索工具单元测试

测试 DocLoader 文档切分 + KnowledgeDB 向量检索 + Retriever 一站式检索。
chromadb 未安装时自动 skip。

注：硅基流动 embedding 需要真实 API key，单元测试通过
monkeypatch 注入 fake embedding 函数避免网络调用。
"""
import json
from pathlib import Path

import pytest

chromadb = pytest.importorskip("chromadb")

from tools.rag.doc_loader import DocLoader, DocChunk
from tools.rag.knowledge_db import KnowledgeDB
from tools.rag.retriever import Retriever


# ---------- Fake Embedding ----------

class _FakeEmbeddingClient:
    """测试用假 embedding 客户端：让"包含查询关键词的文档"相似度最高

    维度固定 8。计算方式：
    - 把文本里出现的汉字当 token，过滤常见停用词
    - 向量第 0 维 = 文本 token 数；第 1 维 = 与 query 共享的 token 数
    - query embed_query 时返回一个"查询向量"

    这样 fake embedding 的行为可预测：
    - query 包含"退货" → 含"退货"字的 chunk 相似度最高
    - query 不命中任何 chunk → 随机性决定 Top1（但 len 不会 > 0 因 top_k 截断）

    真实场景下由硅基流动 API 算语义向量。
    """
    dim = 8
    # 极简"分词"：单字列表 + 停用词过滤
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
        # 后 6 维随便填点差异化信息（基于 token 字符 ord 简单 hash）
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
    """注入假 embedding 客户端（替换硅基流动，避免网络调用）"""
    fake = _FakeEmbeddingClient()
    import tools.rag.embedding_client as ec_mod
    import tools.rag.knowledge_db as kd_mod

    monkeypatch.setattr(ec_mod, "_client_singleton", fake)
    monkeypatch.setattr(kd_mod, "get_embedding_client", lambda: fake)
    return fake


# ---------- DocLoader ----------

def test_doc_loader_split(tmp_path: Path):
    """文档加载 + 切分"""
    f = tmp_path / "test.md"
    f.write_text(
        "这是第一段内容，关于退货政策。\n\n"
        "这是第二段内容，关于配送说明。\n\n"
        "这是第三段内容，关于支付方式。",
        encoding="utf-8",
    )
    loader = DocLoader(knowledge_dir=tmp_path, chunk_size=100, chunk_overlap=10)
    chunks = loader.load_all()
    assert len(chunks) >= 1  # 至少 1 个 chunk
    assert all(isinstance(c, DocChunk) for c in chunks)
    assert all(c.source == "test.md" for c in chunks)
    assert all(c.content for c in chunks)
    # 全部内容应被加载（三段都在某个 chunk 中）
    all_text = "".join(c.content for c in chunks)
    assert "退货政策" in all_text
    assert "配送说明" in all_text
    assert "支付方式" in all_text


def test_doc_loader_empty_dir(tmp_path: Path):
    """空目录返回空列表"""
    loader = DocLoader(knowledge_dir=tmp_path)
    assert loader.load_all() == []


def test_doc_loader_nonexistent_dir(tmp_path: Path):
    """不存在的目录返回空列表"""
    loader = DocLoader(knowledge_dir=tmp_path / "nonexistent")
    assert loader.load_all() == []


# ---------- KnowledgeDB ----------

def test_knowledge_db_add_and_query(tmp_path: Path, fake_embedding, monkeypatch):
    """入库 + 检索（fake embedding；mock chroma 让排序可控）"""
    db = KnowledgeDB(db_dir=tmp_path / "chroma")
    chunks = [
        DocChunk(id="faq.md#0", content="七天无理由退货，自签收之日起7天内可以退货。", source="faq.md", chunk_index=0),
        DocChunk(id="faq.md#1", content="支持微信支付、支付宝、银联卡等支付方式。", source="faq.md", chunk_index=1),
        DocChunk(id="ship.md#0", content="全国包邮，一般3-5天送达。偏远地区5-7天。", source="ship.md", chunk_index=0),
    ]
    # 走同步包装（测试是同步上下文）
    count = db.add_documents_sync(chunks)
    assert count == 3
    assert db.count == 3

    # mock chroma query：模拟"含退货的 chunk 排第一"——验证结构而非语义
    def _fake_chroma_query(query_embeddings, n_results, **_kw):
        return {
            "documents": [["七天无理由退货，自签收之日起7天内可以退货。", "支持微信支付、支付宝、银联卡等支付方式。"]],
            "metadatas": [[{"source": "faq.md", "chunk_index": 0}, {"source": "faq.md", "chunk_index": 1}]],
            "distances": [[0.1, 0.5]],
        }
    monkeypatch.setattr(db._collection, "query", _fake_chroma_query)

    # 检索退货相关
    results = db.query_sync("怎么退货", top_k=2)
    assert len(results) > 0
    assert "退货" in results[0]["content"]
    assert results[0]["score"] > 0


def test_knowledge_db_query_empty(tmp_path: Path, fake_embedding):
    """空知识库检索返回空列表"""
    db = KnowledgeDB(db_dir=tmp_path / "chroma_empty")
    db._ensure_client()
    assert db.query_sync("任意查询", top_k=3) == []


# ---------- Retriever ----------

def test_retriever_search(tmp_path: Path, fake_embedding):
    """一站式检索：加载文档 → 入库 → 检索（fake embedding）"""
    # 准备知识库文件
    kd = tmp_path / "knowledge"
    kd.mkdir()
    (kd / "faq.md").write_text(
        "退换货政策：七天无理由退货，签收后7天内可退货。\n\n"
        "质量问题15天内可退换，运费由卖家承担。",
        encoding="utf-8",
    )

    # db_dir 注入 tmp_path 实现测试隔离，避免污染真实 storage/chromadb
    retriever = Retriever(knowledge_dir=kd, db_dir=tmp_path / "chroma")
    # 首次检索会自动构建索引
    result = retriever.search("退货")
    assert isinstance(result, str)
    # 应该返回 JSON 列表
    data = json.loads(result)
    assert len(data) > 0
    assert "content" in data[0]


def test_retriever_search_no_docs(tmp_path: Path, fake_embedding):
    """知识库目录无文件时返回未找到"""
    # db_dir 注入 tmp_path 实现测试隔离
    retriever = Retriever(
        knowledge_dir=tmp_path / "empty_kb",
        db_dir=tmp_path / "chroma_empty",
    )
    result = retriever.search("任意查询")
    assert "未找到相关文档" in result or "无检索结果" in result


# ========== RAG Prompt 模板（严格/宽松模式） ==========

from tools.rag.prompt_template import build_rag_prompt


def test_build_rag_prompt_strict_has_hard_rules():
    """严格模式：含'暂无相关档案'硬规则"""
    prompt = build_rag_prompt(
        "怎么退货",
        [{"content": "七天无理由退货", "source": "faq.md", "score": 0.9}],
        strict=True,
    )
    assert "参考资料" in prompt
    assert "暂无相关档案" in prompt  # 硬规则存在


def test_build_rag_prompt_relaxed_allows_common_knowledge():
    """宽松模式：不含'暂无相关档案'硬规则，允许常识回答"""
    prompt = build_rag_prompt(
        "这个广告商品多少钱",
        [{"content": "七天无理由退货", "source": "faq.md", "score": 0.3}],
        strict=False,
    )
    assert "参考资料" in prompt
    assert "请直接回复" not in prompt  # 不再强制"请直接回复：暂无相关档案"
    assert "常识" in prompt  # 允许基于常识回答


def test_build_rag_prompt_empty_strict_vs_relaxed():
    """无资料时：严格模式要求兜底文案，宽松模式允许常识回答"""
    strict = build_rag_prompt("冷门问题", None, strict=True)
    relaxed = build_rag_prompt("冷门问题", None, strict=False)
    assert "请直接回复" in strict
    assert "请直接回复" not in relaxed
    assert "常识" in relaxed
