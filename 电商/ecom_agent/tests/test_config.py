from config.settings import settings
from config.path_config import PROJECT_ROOT, LOGS_DIR, STORAGE_DIR


def test_settings_loads_llm_config():
    assert settings.LLM_MODEL == "deepseek-v4-flash"
    assert settings.DEEPSEEK_API_KEY.startswith("sk-")
    assert 0.0 <= settings.LLM_TEMPERATURE <= 2.0
    assert settings.LLM_MAX_TOKENS > 0
    assert settings.LLM_BASE_URL.startswith("https://")


def test_settings_loads_server_config():
    assert settings.SERVER_PORT == 8000
    assert settings.APP_ENV == "dev"
    assert settings.SERVER_HOST == "0.0.0.0"


def test_settings_loads_n8n_config():
    assert settings.N8N_HOST.startswith("http://")
    assert "/api/n8n/callback" in settings.N8N_CALLBACK


def test_settings_session_ttl_positive():
    assert settings.SESSION_TTL_SECONDS > 0


def test_path_constants_exist():
    assert PROJECT_ROOT.exists()
    assert LOGS_DIR.name == "logs"
    assert STORAGE_DIR.name == "storage"
