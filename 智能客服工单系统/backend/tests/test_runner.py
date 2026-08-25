"""评测运行器单元测试（不依赖外部 API）。"""
from pathlib import Path

from app.eval.runner import load_jsonl, norm, precheck_dataset

# tests/ → backend/ → 项目根
DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "eval"


class TestNorm:
    def test_whitespace_normalization(self):
        assert norm("12 个月") == "12个月"
        assert norm("1-2 天") == "1-2天"
        assert norm("") == ""


class TestLoadJsonl:
    def test_golden_qa_loads(self):
        qa = load_jsonl(DATA_DIR / "golden_qa.jsonl")
        assert len(qa) == 100

    def test_golden_intent_loads(self):
        intent = load_jsonl(DATA_DIR / "golden_intent.jsonl")
        assert len(intent) == 30


class TestPrecheck:
    def test_dataset_precheck_passes(self):
        res = precheck_dataset()
        assert res["passed"] is True
        # 5 项检查全过
        assert all(ok for _, ok, _ in res["checks"])
