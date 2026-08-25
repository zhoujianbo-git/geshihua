"""Query 预处理器（LLM 驱动）

RAG 7 步流程第 1 步：对用户原始 query 做轻量 LLM 预处理
- 口语润色：把口语化的提问改写成更标准的检索 query
- 错别字修正：纠正明显错别字（如"退货"误写为"退换货"等）

设计要点：
- 用 settings 的 LLM 配置调 LLM（doubao/deepseek 等）
- 轻量调用：max_tokens 限制 64，temperature=0
- 失败回退原 query：不阻塞检索流程
- 可配置开关（环境变量 RAG_QUERY_PREPROCESS_ENABLED，默认 "1" 开启）

注：用户已确认溯源场景（提取溯源编号/商品ID）暂不做元数据过滤，
本预处理仅做口语润色与错别字修正。
"""
from __future__ import annotations

import os
import re
from typing import Optional

from config.log_config import get_logger
from config.settings import get_settings

logger = get_logger("rag.query_preprocessor")


# 预处理开关（环境变量优先；默认开启）
def _is_preprocess_enabled() -> bool:
    val = os.environ.get("RAG_QUERY_PREPROCESS_ENABLED", "1")
    return val.strip() in ("1", "true", "True", "yes", "on")


# 预处理 system prompt（精炼，控制 max_tokens）
_PREPROCESS_SYSTEM_PROMPT = (
    "你是查询预处理助手。任务：把用户口语化的检索提问改写为标准检索 query。\n"
    "规则：\n"
    "1. 纠正明显错别字（如「退换货」改为「退货」，仅在确实是错别字时纠正）\n"
    "2. 把口语化表达改为书面语（如「咋退货」改为「如何退货」）\n"
    "3. 保留原意，不增加未提及的信息\n"
    "4. 只输出改写后的 query，不要任何解释、标点、引号\n"
    "5. 若原 query 已足够清晰，原样输出"
)


# 预处理输出长度上限（防止 LLM 啰嗦）
_PREPROCESS_MAX_TOKENS = 64


class QueryPreprocessor:
    """LLM 驱动的 Query 预处理器"""

    def __init__(self, llm=None, *, enabled: Optional[bool] = None) -> None:
        # llm 可注入（测试用）；默认懒加载（避免模块 import 时连 LLM）
        self._llm = llm
        self._enabled = _is_preprocess_enabled() if enabled is None else enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _get_llm(self):
        if self._llm is None:
            # 延迟 import 避免 RAG 模块加载触发 langgraph 链
            from llm_adapter.llm_factory import create_llm

            self._llm = create_llm()
        return self._llm

    async def preprocess(self, query: str) -> str:
        """预处理 query

        Args:
            query: 用户原始 query

        Returns:
            预处理后的 query；若关闭预处理或失败则返回原 query
        """
        if not query or not query.strip():
            return query

        if not self._enabled:
            return query

        # 超短 query（<=4 字）通常是关键词，不需要润色
        if len(query.strip()) <= 4:
            return query

        try:
            llm = self._get_llm()
            messages = [
                {"role": "system", "content": _PREPROCESS_SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ]
            # 直接调底层 chat，绕过 agent 的 system_prompt 体系
            rewritten = await llm.chat(
                messages,
                temperature=0.0,
                max_tokens=_PREPROCESS_MAX_TOKENS,
            )
            rewritten = self._clean_output(rewritten)
            if rewritten and rewritten != query:
                logger.info(f"Query 预处理: {query!r} → {rewritten!r}")
                return rewritten
            return query
        except Exception as e:
            # 预处理失败不阻塞检索，回退原 query
            logger.warning(f"Query 预处理失败，使用原 query: {e}")
            return query

    @staticmethod
    def _clean_output(text: str) -> str:
        """清理 LLM 输出：去引号、首尾空白、可能的前缀"""
        if not text:
            return ""
        s = text.strip()
        # 去掉首尾配对引号（中英文）
        if len(s) >= 2 and s[0] in "\"'""''「" and s[-1] in "\"'""''」":
            s = s[1:-1].strip()
        # 去掉常见前缀（如"改写后："等）
        s = re.sub(r"^(改写后|预处理后|结果)[:：]\s*", "", s)
        return s


# ------------------------------------------------------------------
# 全局单例
# ------------------------------------------------------------------

_singleton: Optional[QueryPreprocessor] = None


def get_query_preprocessor() -> QueryPreprocessor:
    """获取全局 Query 预处理器单例"""
    global _singleton
    if _singleton is None:
        _singleton = QueryPreprocessor()
    return _singleton


def reset_query_preprocessor() -> None:
    """重置单例（测试用）"""
    global _singleton
    _singleton = None
