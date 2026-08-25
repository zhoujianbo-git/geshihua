import os
from src.jobs.config import load_config

def test_load_config_merges_env_and_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "limit_per_platform: 5\n"
        "dedup_threshold: 0.9\n"
        "platforms:\n"
        "  liepin:\n"
        "    detail_url: https://www.liepin.com/lptjob/{job_id}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)  # 让 load_dotenv() 在临时目录找 .env（此处无 .env，不污染）

    cfg = load_config(config_path=str(cfg_file))

    assert cfg["limit_per_platform"] == 5
    assert cfg["dedup_threshold"] == 0.9
    assert cfg["deepseek_api_key"] == "test-key"
    assert cfg["platforms"]["liepin"]["detail_url"] == "https://www.liepin.com/lptjob/{job_id}"
