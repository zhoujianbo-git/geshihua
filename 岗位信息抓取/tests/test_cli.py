from unittest.mock import patch, MagicMock
from main import main

def test_run_dispatches_pipeline(tmp_path):
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "u", "deepseek_model": "m",
           "output_dir": str(tmp_path), "profile_dir": str(tmp_path / "p"),
           "limit_per_platform": 1, "delay_range": [0, 0], "dedup_threshold": 0.9,
           "platforms": {"liepin": {"login_url": "x", "search_url": "x", "xhr_endpoint_pattern": "",
                                     "detail_url": "x"}}}
    fake_done = {"stage": "done", "count": 0, "jobs": [], "json": "a.json", "md": "a.md"}
    with patch("main.load_config", return_value=cfg), \
         patch("main.run_pipeline", return_value={"jobs": [], "json": "a.json", "md": "a.md", "query": None}) as rp:
        code = main(["run", "深圳 AI", "--platforms", "liepin"])
    assert code == 0
    assert rp.called
    # 传给 run_pipeline 的参数：requirement、平台列表、limit
    args, kwargs = rp.call_args
    assert args[0] == "深圳 AI"
    assert args[1] == ["liepin"]

def test_check_no_key_exits_nonzero():
    with patch("main.load_config", return_value={"deepseek_api_key": None, "platforms": {}}):
        assert main(["check"]) == 2
