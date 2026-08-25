from config.config import (
    BASE_DIR,
    knowledge_config,
    llm_config,
    rabbitmq_config,
)

# 知识库路径
RAW_DOCS_DIR = knowledge_config.RAW_DOCS_DIR
VECTOR_DB_DIR = knowledge_config.VECTOR_DB_DIR
LOGS_DIR = knowledge_config.LOGS_DIR
MD5_RECORD_FILE = knowledge_config.MD5_RECORD_FILE
HISTORY_FILE = knowledge_config.HISTORY_FILE
USERS_FILE = knowledge_config.USERS_FILE
PERMISSIONS_FILE = knowledge_config.PERMISSIONS_FILE
CHUNK_SCORE_FILE = knowledge_config.CHUNK_SCORE_FILE

# 知识库参数
COLLECTION_NAME = knowledge_config.COLLECTION_NAME
CHUNK_SIZE = knowledge_config.CHUNK_SIZE
CHUNK_OVERLAP = knowledge_config.CHUNK_OVERLAP
MAX_HISTORY_ROUND = knowledge_config.MAX_HISTORY_ROUND
JWT_SECRET = knowledge_config.JWT_SECRET
JWT_EXPIRE_HOURS = knowledge_config.JWT_EXPIRE_HOURS

# 大模型参数
LLM_API_URL = llm_config.API_URL
LLM_API_KEY = llm_config.API_KEY
LLM_MODEL_NAME = llm_config.MODEL_NAME
LLM_TEMPERATURE = llm_config.TEMPERATURE

# RabbitMQ
RABBITMQ_HOST = rabbitmq_config.HOST
RABBITMQ_PORT = rabbitmq_config.PORT
RABBITMQ_USER = rabbitmq_config.USER
RABBITMQ_PASSWORD = rabbitmq_config.PASSWORD
RABBITMQ_VHOST = rabbitmq_config.VHOST
RABBITMQ_QUEUE = rabbitmq_config.QUEUE_NAME

__all__ = [
    "BASE_DIR",
    "RAW_DOCS_DIR",
    "VECTOR_DB_DIR",
    "LOGS_DIR",
    "MD5_RECORD_FILE",
    "HISTORY_FILE",
    "USERS_FILE",
    "PERMISSIONS_FILE",
    "CHUNK_SCORE_FILE",
    "COLLECTION_NAME",
    "CHUNK_SIZE",
    "CHUNK_OVERLAP",
    "MAX_HISTORY_ROUND",
    "JWT_SECRET",
    "JWT_EXPIRE_HOURS",
    "LLM_API_URL",
    "LLM_API_KEY",
    "LLM_MODEL_NAME",
    "LLM_TEMPERATURE",
    "RABBITMQ_HOST",
    "RABBITMQ_PORT",
    "RABBITMQ_USER",
    "RABBITMQ_PASSWORD",
    "RABBITMQ_VHOST",
    "RABBITMQ_QUEUE",
]