from pathlib import Path

# 项目根目录：config/path_config.py 的上两级
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 日志目录
LOGS_DIR = PROJECT_ROOT / "logs"
LOGS_RUNTIME_DIR = LOGS_DIR / "runtime"
LOGS_LLM_CALL_DIR = LOGS_DIR / "llm_call"
LOGS_N8N_CALL_DIR = LOGS_DIR / "n8n_call"
LOGS_ERROR_DIR = LOGS_DIR / "error"

# 存储目录
STORAGE_DIR = PROJECT_ROOT / "storage"
STORAGE_CHECKPOINTS_DIR = STORAGE_DIR / "checkpoints"
STORAGE_KNOWLEDGE_DIR = STORAGE_DIR / "knowledge_files"
STORAGE_TEMP_DIR = STORAGE_DIR / "temp_cache"
STORAGE_UPLOAD_DIR = STORAGE_DIR / "upload"
# 向量库 embedding 模型目录（BAAI/bge-small-zh-v1.5 预下载位置）
STORAGE_EMBEDDING_MODEL_DIR = STORAGE_DIR / "embedding_model"


def ensure_dirs():
    """启动时确保所有运行目录存在"""
    for d in [
        LOGS_DIR, LOGS_RUNTIME_DIR, LOGS_LLM_CALL_DIR,
        LOGS_N8N_CALL_DIR, LOGS_ERROR_DIR,
        STORAGE_DIR, STORAGE_CHECKPOINTS_DIR, STORAGE_KNOWLEDGE_DIR,
        STORAGE_TEMP_DIR, STORAGE_UPLOAD_DIR,
    ]:
        d.mkdir(parents=True, exist_ok=True)
