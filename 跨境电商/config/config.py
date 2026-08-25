import os
from pathlib import Path
from dotenv import load_dotenv
from typing import Optional

# 项目根目录：config 文件夹的上一级
BASE_DIR = Path(__file__).resolve().parent.parent

# 显式加载项目根目录的 .env 文件
load_dotenv(BASE_DIR / ".env", override=True)


class RedisConfig:
    HOST: str = os.getenv("REDIS_HOST", "localhost")
    PORT: int = int(os.getenv("REDIS_PORT", 6379))
    PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")
    DB: int = int(os.getenv("REDIS_DB", 0))

    @property
    def url(self) -> str:
        if self.PASSWORD:
            return f"redis://:{self.PASSWORD}@{self.HOST}:{self.PORT}/{self.DB}"
        return f"redis://{self.HOST}:{self.PORT}/{self.DB}"


class OpenAIConfig:
    API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    API_BASE: str = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")


class ChromaDBConfig:
    PATH: Path = BASE_DIR / os.getenv("CHROMADB_PATH", "./data/knowledge/vector_db")


class DocumentsConfig:
    PATH: Path = BASE_DIR / os.getenv("DOCUMENTS_PATH", "./data/knowledge/raw_docs")


class APIConfig:
    HOST: str = os.getenv("API_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("API_PORT", 9000))


class LogConfig:
    LEVEL: str = os.getenv("LOG_LEVEL", "INFO")


class KnowledgeConfig:
    """知识库相关配置"""
    RAW_DOCS_DIR: Path = DocumentsConfig.PATH
    VECTOR_DB_DIR: Path = ChromaDBConfig.PATH
    LOGS_DIR: Path = BASE_DIR / "data" / "knowledge" / "logs"
    MD5_RECORD_FILE: Path = LOGS_DIR / "file_md5_record.json"
    HISTORY_FILE: Path = LOGS_DIR / "chat_history.json"
    USERS_FILE: Path = LOGS_DIR / "users.json"
    PERMISSIONS_FILE: Path = LOGS_DIR / "permissions.json"
    CHUNK_SCORE_FILE: Path = LOGS_DIR / "chunk_score_stat.json"

    COLLECTION_NAME: str = os.getenv("KNOWLEDGE_COLLECTION_NAME", "knowledge_base_collection")
    CHUNK_SIZE: int = int(os.getenv("KNOWLEDGE_CHUNK_SIZE", "1000"))
    CHUNK_OVERLAP: int = int(os.getenv("KNOWLEDGE_CHUNK_OVERLAP", "150"))
    MAX_HISTORY_ROUND: int = int(os.getenv("KNOWLEDGE_MAX_HISTORY_ROUND", "7"))
    JWT_SECRET: str = os.getenv("JWT_SECRET", "cross-border-beauty-agent-secret-key-2026")
    JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "24"))


class RabbitMQConfig:
    HOST: str = os.getenv("RABBITMQ_HOST", "192.168.1.11")
    PORT: int = int(os.getenv("RABBITMQ_PORT", 5672))
    USER: str = os.getenv("RABBITMQ_USER", "admin")
    PASSWORD: str = os.getenv("RABBITMQ_PASSWORD", "123456")
    VHOST: str = os.getenv("RABBITMQ_VHOST", "/")
    QUEUE_NAME: str = os.getenv("RABBITMQ_QUEUE", "vector_write_queue")


class N8nConfig:
    """ n8n 工作流引擎配置 """
    HOST: str = os.getenv("N8N_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("N8N_PORT", 5678))
    API_KEY: str = os.getenv("N8N_API_KEY", "")
    # n8n 调用后端业务API的基地址
    WEBHOOK_BASE: str = os.getenv("N8N_WEBHOOK_BASE", "http://localhost:9002")

    @property
    def base_url(self) -> str:
        return f"http://{self.HOST}:{self.PORT}"


class LLMConfig:
    """大模型接口配置"""
    API_URL: str = os.getenv("LLM_API_URL", "http://127.0.0.1:9000/v1/chat/completions")
    API_KEY: str = os.getenv("LLM_API_KEY", "")
    MODEL_NAME: str = os.getenv("LLM_MODEL_NAME", "deepseek-chat")
    TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.1"))


class FeishuConfig:
    """飞书机器人配置"""
    @property
    def WEBHOOK_URL(self) -> str:
        return os.getenv("FEISHU_WEBHOOK_URL", "")

    @property
    def WEBHOOK_SECRET(self) -> str:
        return os.getenv("FEISHU_WEBHOOK_SECRET", "")

    @property
    def MANAGER_ID(self) -> str:
        return os.getenv("FEISHU_MANAGER_ID", "")

    @property
    def APP_ID(self) -> str:
        """企业自建应用 App ID（卡片交互回调必需，发消息走应用API）"""
        return os.getenv("FEISHU_APP_ID", "")

    @property
    def APP_SECRET(self) -> str:
        return os.getenv("FEISHU_APP_SECRET", "")

    @property
    def CHAT_ID(self) -> str:
        """采购通知群的 chat_id（应用API发消息到群必需）"""
        return os.getenv("FEISHU_CHAT_ID", "")


redis_config = RedisConfig()
openai_config = OpenAIConfig()
chromadb_config = ChromaDBConfig()
documents_config = DocumentsConfig()
api_config = APIConfig()
log_config = LogConfig()
knowledge_config = KnowledgeConfig()
rabbitmq_config = RabbitMQConfig()
n8n_config = N8nConfig()
llm_config = LLMConfig()
feishu_config = FeishuConfig()
