"""
查询改写模块
将口语化、模糊的提问改写为检索友好的规范查询，并扩展关键词
"""
import json
from typing import Dict, List
import requests
from knowledge_agent.core.config import LLM_API_URL, LLM_API_KEY, LLM_MODEL_NAME

REWRITE_PROMPT = """你是 RAG 系统的查询改写专家。将用户口语化提问改写为适合向量检索的规范查询。
改写规则：
1. 保留核心语义，去除口语化表达（"咋"→"如何"，"啥"→"什么"，"多少"→"数量统计"）
2. 补充领域关键词（"退货"→"退货退款流程 售后政策"）
3. 如有缩写或别名，展开为全称（"ASIN"→"亚马逊标准识别号 ASIN"）
4. 如果问题含多个意图，拆分为多个子查询
5. 改写后的查询应贴合企业内部知识库的书面表达风格

仅返回 JSON：
{
  "rewritten_queries": ["规范查询1", "规范查询2"],
  "expanded_keywords": ["扩展关键词1", "扩展关键词2"]
}

用户原始提问：{query}
意图分类：{intent}
对话历史：{history}
"""


# 无需改写的意图
SKIP_REWRITE_INTENTS = {"chitchat", "factual_qa"}


def rewrite_query(query: str, intent: str, history: str = "") -> Dict:
    """
    查询改写与关键词扩展
    
    Args:
        query:   用户原始提问
        intent:  意图分类结果（factual_qa / procedural / ...）
        history: 最近对话历史
    
    Returns:
        {
            "rewritten_queries": ["改写查询1", "改写查询2"],
            "expanded_keywords": ["关键词1", "关键词2"]
        }
    """
    # 闲聊或简单事实问题不需要改写
    if intent in SKIP_REWRITE_INTENTS:
        return {
            "rewritten_queries": [query],
            "expanded_keywords": [],
        }

    prompt = REWRITE_PROMPT.format(
        query=query,
        intent=intent,
        history=history or "无",
    )

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": LLM_MODEL_NAME,
        "temperature": 0.1,
        "messages": [{"role": "user", "content": prompt}],
    }

    try:
        resp = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=10)
        content = resp.json()["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        result = json.loads(content)

        # 确保原始查询始终包含在改写列表中
        rewritten = result.get("rewritten_queries", [])
        if query not in rewritten:
            rewritten.insert(0, query)
        result["rewritten_queries"] = rewritten[:3]  # 最多 3 条改写，避免检索膨胀

        return result
    except Exception as e:
        print(f"[QueryRewriter] LLM 调用失败，返回原始查询: {e}")
        return {
            "rewritten_queries": [query],
            "expanded_keywords": [],
        }
