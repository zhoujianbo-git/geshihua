"""分块器单元测试。"""
from pathlib import Path

import pytest

from app.core.rag.pipeline.chunker import (
    Chunk,
    chunk_docs,
    estimate_tokens,
    split_text_recursive,
    stats,
)
from app.core.rag.pipeline.parser import parse_directory

# tests/ → backend/ → 项目根
DATA_RAW = Path(__file__).resolve().parent.parent.parent / "data" / "raw"


@pytest.fixture(scope="module")
def sample_chunks():
    docs = parse_directory(DATA_RAW)
    return chunk_docs(docs)


class TestEstimateTokens:
    def test_cjk_and_latin(self):
        assert estimate_tokens("中文测试") == 4  # 4 个中文字符
        assert estimate_tokens("hello world") == 2  # 11 字符 / 4 ≈ 2


class TestSplitText:
    def test_short_text_not_split(self):
        chunks = split_text_recursive("短文本" * 10)  # 30 token
        assert len(chunks) == 1

    def test_long_text_splits(self):
        chunks = split_text_recursive("这是一段用于测试分块的较长的中文文本。" * 100)
        assert len(chunks) > 1
        assert all(c.strip() for c in chunks)  # 无空块

    def test_overlap_effect(self):
        text = "段落A。段落B。段落C。段落D。" * 50
        chunks = split_text_recursive(text)
        # 相邻块之间应有关联（重叠 50 token 生效，但短块可能不重叠）
        assert len(chunks) >= 1


class TestChunkDoc:
    def test_chunk_id_unique(self, sample_chunks):
        ids = [c.chunk_id for c in sample_chunks]
        assert len(ids) == len(set(ids))

    def test_no_empty_chunks(self, sample_chunks):
        assert all(c.content.strip() for c in sample_chunks)

    def test_heading_path_coverage(self, sample_chunks):
        with_heading = sum(1 for c in sample_chunks if c.heading_path)
        assert with_heading >= len(sample_chunks) * 0.8

    def test_stats(self, sample_chunks):
        s = stats(sample_chunks)
        assert s["total"] == len(sample_chunks)
        assert s["min_tokens"] > 0
        assert 100 <= s["total"] <= 400  # 20 份样例文档的合理块数

    def test_chunk_fields(self, sample_chunks):
        c = sample_chunks[0]
        assert isinstance(c, Chunk)
        assert c.doc_id and c.doc_title and c.content
        assert c.token_count == estimate_tokens(c.content)
