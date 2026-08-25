from unittest.mock import patch, MagicMock
from src.jobs.deepseek_parser import parse_requirement, _naive_parse

def test_naive_parse_fallback():
    q = _naive_parse("深圳 AI Agent 实习 15k以下 硕士")
    assert q.city == "深圳"
    assert q.salary_max == 15.0
    assert q.education == "硕士"
    assert q.job_type == "实习"
    assert "AI" in q.keywords

def test_parse_requirement_uses_api_and_parses_json():
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "https://api.deepseek.com",
           "deepseek_model": "deepseek-chat"}
    fake = MagicMock()
    fake.choices = [MagicMock(message=MagicMock(content='{"keywords":["AI"],"city":"深圳","salary_max":15,"salary_unit":"K/月","job_type":"实习","education":"硕士"}'))]
    with patch("src.jobs.deepseek_parser._call_deepseek", return_value=fake) as m:
        q = parse_requirement("深圳 AI Agent 实习 15k以下 硕士", cfg)
    assert m.called
    assert q.city == "深圳"
    assert q.salary_max == 15.0
    assert q.education == "硕士"

def test_parse_requirement_falls_back_on_bad_json():
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "https://api.deepseek.com",
           "deepseek_model": "deepseek-chat"}
    fake = MagicMock()
    fake.choices = [MagicMock(message=MagicMock(content="not json"))]
    with patch("src.jobs.deepseek_parser._call_deepseek", return_value=fake):
        q = parse_requirement("深圳 AI 实习", cfg)
    assert q.city == "深圳"  # 朴素回退
