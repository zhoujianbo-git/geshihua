"""解析器单元测试（不依赖外部 API）。"""
from pathlib import Path

import pytest

from app.core.rag.pipeline.parser import ParsedDoc, _parse_markdown, parse_directory, parse_file

# tests/ → backend/ → 项目根
DATA_RAW = Path(__file__).resolve().parent.parent.parent / "data" / "raw"


class TestParseMarkdown:
    def test_heading_path_tracking(self, tmp_path):
        """标题层级应正确记录 heading_path。"""
        p = tmp_path / "dummy.md"
        p.write_text("# 标题1\n正文1\n## 子标题\n正文2\n", encoding="utf-8")
        els = _parse_markdown(p)
        assert els[0].heading_path == "标题1"  # 标题1
        assert els[1].heading_path == "标题1"  # 正文1
        assert els[2].heading_path == "标题1/子标题"  # 子标题
        assert els[3].heading_path == "标题1/子标题"  # 正文2

    def test_unsupported_extension(self, tmp_path):
        p = tmp_path / "bad.exe"
        p.write_bytes(b"x")
        with pytest.raises(ValueError):
            parse_file(p)


class TestParseDirectory:
    def test_parses_all_sample_docs(self):
        """20 份样例文档应全部解析成功且非空。"""
        docs = parse_directory(DATA_RAW)
        assert len(docs) == 20
        assert all(len(d.elements) > 0 for d in docs)

    def test_parsed_doc_structure(self):
        docs = parse_directory(DATA_RAW)
        d = docs[0]
        assert isinstance(d, ParsedDoc)
        assert d.doc_id and d.title and d.source_path
