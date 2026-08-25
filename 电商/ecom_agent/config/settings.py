from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置，从 .env.dev 加载"""

    model_config = SettingsConfigDict(
        env_file=".env.dev",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # 环境
    APP_ENV: str = "dev"

    # LLM
    DEEPSEEK_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-v4-flash"
    LLM_BASE_URL: str = ""
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2048

    # Redis
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    SESSION_TTL_SECONDS: int = 1800

    # N8n
    N8N_HOST: str = "http://127.0.0.1:5678"
    N8N_CALLBACK: str = "http://127.0.0.1:8000/api/n8n/callback"

    # 飞书售后群机器人 webhook
    FEISHU_WEBHOOK_URL: str = ""

    # 飞书自建应用（审批 + 长连接）
    FEISHU_APP_ID: str = ""
    FEISHU_APP_SECRET: str = ""
    FEISHU_CHAT_ID: str = ""

    # 飞书审批（方案 B：后端直连审批 API）
    # 审批定义编码：飞书开放平台 → 审批 → 创建审批定义后获取
    FEISHU_APPROVAL_CODE: str = ""
    # 可选：指定审批人 open_id（不配则用审批定义的默认流程）
    FEISHU_APPROVER_OPEN_ID: str = ""

    # 飞书多维表格台账（数据同步自动写，无需审批）
    # 未配置时跳过台账写入，不影响落库/对账主流程
    FEISHU_BITABLE_APP_TOKEN: str = ""
    FEISHU_BITABLE_TABLE_ID: str = ""

    # Embedding（硅基流动，OpenAI 兼容协议）
    SILICONFLOW_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = "https://api.siliconflow.cn/v1"
    EMBEDDING_MODEL: str = "BAAI/bge-large-zh-v1.5"
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_TIMEOUT: float = 30.0

    # MinerU 文档解析（PDF/DOC/DOCX 等复杂文档 → Markdown）
    MINERU_TOKEN: str = ""

    # 服务
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000

    # 日志
    LOG_LEVEL: str = "INFO"

    # 鉴权（简单 token 校验，不接 OAuth）
    SERVER_API_KEY: str = "dev-key"

    # 限流（每 IP 每分钟最大请求数）
    RATE_LIMIT_PER_MINUTE: int = 60

    # M5 数据同步 Agent
    SYNC_DB_PATH: str = "storage/sync_data.db"
    SYNC_MOCK_DIR: str = "storage/sync_mock"
    SYNC_RECONCILE_THRESHOLD: float = 0.05
    SYNC_ROAS_LOW: float = 1.0
    SYNC_ROAS_MEDIUM: float = 2.0


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
