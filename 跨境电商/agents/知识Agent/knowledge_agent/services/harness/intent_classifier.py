"""
意图识别模块
对用户提问进行 7 类意图分类，决定后续检索策略
"""

from enum import Enum
from typing import Dict
import json
import requests
from knowledge_agent.core.config import LLM_API_URL, LLM_API_KEY, LLM_MODEL_NAME


class QueryIntent(Enum):
    """7 类查询意图"""
    FACTUAL_QA = "factual_qa"        # 事实型：某产品成分是什么
    PROCEDURAL = "procedural"         # 流程型：如何申请退货
    COMPARISON = "comparison"         # 对比型：A产品和B产品哪个好
    DATA_QUERY = "data_query"         # 数据型：本月采购量是多少
    TROUBLESHOOT = "troubleshoot"     # 排障型：为什么物流显示异常
    CHITCHAT = "chitchat"             # 闲聊型：你好、谢谢
    MULTI_TURN = "multi_turn"         # 多轮追问：上一个问题再详细说说


# 意图 → 检索参数配置
INTENT_CONFIG = {
    "factual_qa":   {"top_k": 6,  "threshold": 0.35, "vector_w": 0.6, "bm25_w": 0.4},
    "procedural":   {"top_k": 8,  "threshold": 0.30, "vector_w": 0.7, "bm25_w": 0.3},
    "comparison":   {"top_k": 10, "threshold": 0.25, "vector_w": 0.5, "bm25_w": 0.5},
    "data_query":   {"top_k": 4,  "threshold": 0.40, "vector_w": 0.3, "bm25_w": 0.7},
    "troubleshoot": {"top_k": 6,  "threshold": 0.30, "vector_w": 0.6, "bm25_w": 0.4},
    "chitchat":     {"top_k": 0,  "threshold": 0.0,  "vector_w": 0.0, "bm25_w": 0.0},
    "multi_turn":   {"top_k": 6,  "threshold": 0.30, "vector_w": 0.6, "bm25_w": 0.4},
}


INTENT_PROMPT = """你是一个查询意图分类器。分析用户提问的意图类型，仅返回 JSON：
{{
  "intent": "factual_qa|procedural|comparison|data_query|troubleshoot|chitchat|multi_turn",
  "keywords": ["关键词1", "关键词2"],
  "category_hint": "运营|采购|物流|财务|客服|合规|通用",
  "needs_rewrite": true,
  "rewrite_suggestion": "改写后的检索查询"
}}

分类规则：
- factual_qa：询问某个事实、定义、规则
- procedural：询问操作流程、步骤
- comparison：对比两个或多个对象
- data_query：查询具体数据、数字、统计
- troubleshoot：排查异常、报错、问题原因
- chitchat：问候、感谢、闲聊
- multi_turn：对上一轮问题的追问或补充

用户提问：{query}
对话历史：{history}
"""


def classify_intent(query: str, history: str = "") -> Dict:
    """
    使用 LLM 对查询进行意图分类

    Args:
        query:   用户原始提问
        history: 最近对话历史（可选）

    Returns:
        包含 intent、keywords、needs_rewrite 等字段的字典
    """
    prompt = INTENT_PROMPT.format(query=query, history=history or "无")

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": LLM_MODEL_NAME,
        "temperature": 0.0,
        "messages": [{"role": "user", "content": prompt}],
    }

    try:
        resp = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=10)
        content = resp.json()["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        result = json.loads(content)
        # 校验 intent 是否合法
        if result.get("intent") not in [e.value for e in QueryIntent]:
            result["intent"] = "factual_qa"
        return result
    except Exception as e:
        print(f"[IntentClassifier] LLM 调用失败，降级为 factual_qa: {e}")
        return {
            "intent": "factual_qa",
            "keywords": [],
            "category_hint": "通用",
            "needs_rewrite": False,
        }


def get_intent_config(intent: str) -> Dict:
    """获取意图对应的检索参数配置"""
    return INTENT_CONFIG.get(intent, INTENT_CONFIG["factual_qa"])
