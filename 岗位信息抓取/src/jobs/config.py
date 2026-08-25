import os
import yaml
from dotenv import load_dotenv

_DEFAULT_CONFIG_PATH = "config.yaml"


def load_config(config_path: str = _DEFAULT_CONFIG_PATH) -> dict:
    load_dotenv()
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg["deepseek_api_key"] = os.getenv("DEEPSEEK_API_KEY")
    cfg["deepseek_base_url"] = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    cfg["output_dir"] = os.getenv("OUTPUT_DIR", "output")
    cfg["profile_dir"] = os.getenv("PROFILE_DIR", "profiles")
    return cfg
