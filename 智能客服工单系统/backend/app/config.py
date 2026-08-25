"""应用配置：.env（密钥）+ config.yaml（业务参数）合并。

分层原则（对应模板的 config.yaml 哲学）：
- .env：密钥与连接串（不进 git）
- config.yaml：模型、阈值、路径、超时等业务参数（进 git，可评审）

用法：
    from app.config import get_settings
    settings = get_settings()   # 全局单例
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 目录（config.yaml 所在）
BASE_DIR = Path(__file__).resolve().parent.parent


def _flatten_yaml(data: dict, prefix: str = "") -> dict:
    """展平嵌套 dict：{"llm": {"primary_model": "x"}} → {"llm_primary_model": "x"}。

    支持多级嵌套；list 值保持原样（如 fallback_models）。
    """
    flat: dict = {}
    for key, value in data.items():
        flat_key = f"{prefix}_{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten_yaml(value, prefix=flat_key))
        else:
            flat[flat_key] = value
    return flat


class Settings(BaseSettings):
    """配置模型。

    env 优先：.env 里的值（密钥）覆盖 config.yaml 的同名参数。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 基础 ----
    app_name: str = "cs-backend"
    app_env: str = "development"
    app_port: int = 8000
    debug: bool = True

    # ---- 数据库 / 缓存 ----
    database_url: str = "mysql+aiomysql://cs:cs123456@localhost:3306/cs"
    redis_url: str = "redis://localhost:6379/0"

    # ---- LLM（key 在 .env，参数在 config.yaml）----
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_primary_model: str = "z-ai/glm-5.1"
    llm_fallback_models: str = "deepseek-v4-pro,moonshotai/kimi-k2.6"
    llm_temperature: float = 0.3
    llm_timeout_seconds: int = 90

    # ---- Embedding ----
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = "qwen/qwen3-embedding-8b"

    # ---- Rerank ----
    rerank_base_url: str = ""
    rerank_api_key: str = ""
    rerank_model: str = "bge-reranker-v2-m3"

    # ---- 业务阈值（BR-1 / BR-3 / BR-5）----
    confidence_threshold: float = 0.75
    writeback_similarity_threshold: float = 0.9
    escalation_timeout_minutes: int = 30

    # ---- RAG 参数 ----
    rag_chunk_size: int = 500
    rag_chunk_overlap: int = 50
    rag_retrieve_top_k: int = 12
    rag_context_top_k: int = 6

    # ---- 路径 ----
    prompts_dir: str = "./prompts"
    logs_dir: str = "./logs"
    chroma_persist_dir: str = "./data/chroma"

    # ---- CORS（逗号分隔，* = 全开）----
    cors_origins: str = "*"

    # ---- 派生属性 ----
    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def chroma_persist_abs(self) -> str:
        """Chroma 持久化目录（相对路径基于 backend/ 解析为绝对路径）。"""
        p = Path(self.chroma_persist_dir)
        if not p.is_absolute():
            p = BASE_DIR / p
        return str(p.resolve())

    @property
    def llm_fallback_model_list(self) -> list[str]:
        return [m.strip() for m in self.llm_fallback_models.split(",") if m.strip()]

    @field_validator("llm_fallback_models", mode="before")
    @classmethod
    def _normalize_fallback_models(cls, v):
        """yaml 里是 list，转成逗号分隔字符串。"""
        if isinstance(v, list):
            return ",".join(str(x) for x in v)
        return v


@lru_cache
def get_settings() -> Settings:
    """配置加载。

    优先级：.env（密钥） > config.yaml（业务参数） > 字段默认值。
    实现：先读 yaml 展平映射，作为 init kwargs 传入；.env 通过 env_file
    机制自动覆盖（env 优先级高于 init）。
    """
    yaml_values = _load_yaml_mapped()
    return Settings(**yaml_values)


def _load_yaml_mapped() -> dict:
    """读 config.yaml，展平并映射到 Settings 字段名。"""
    path = BASE_DIR / "config.yaml"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    flat = _flatten_yaml(data)
    field_names = set(Settings.model_fields)
    result: dict = {}
    for key, value in flat.items():
        if key in field_names:
            result[key] = value
        else:
            for fname in field_names:
                if key.endswith(f"_{fname}"):
                    result[fname] = value
                    break
    return result
