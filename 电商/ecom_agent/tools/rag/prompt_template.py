"""RAG Prompt 模板（统一拼接）

RAG 7 步流程第 5 步：把检索到的精选片段 + 用户 query 拼成统一 Prompt 模板。

两种模式：
- 严格模式（默认，售后 aftersale 用）：只基于参考资料回答，未涵盖回"暂无相关档案"，
  防止编造政策条款
- 宽松模式（客服 guide 用）：参考资料仅供参考，检索结果与问题无关时
  允许基于一般知识自然回答，避免"这个广告商品多少钱"这类消息被机械兜底
"""
from __future__ import annotations

import json
from typing import Any

from config.log_config import get_logger

logger = get_logger("rag.prompt_template")


# 固定模板（严格模式：含 3 条硬性规则）
_RAG_TEMPLATE = """【参考资料】
以下是知识库检索到的相关片段（JSON 数组，每项含 content/source/score 字段）：

{contexts_json}

【用户问题】
{query}

【回答要求（硬性规则，必须严格遵守）】
1. 只能基于上方"参考资料"回答用户问题；若参考资料未涵盖用户问题，请直接回复："暂无相关档案，建议联系人工客服。"
2. 严禁编造、臆测、补充资料以外的信息；不确定的内容如实说明。
3. 引用资料时，请在关键信息后用括号标注来源文件名，例如：（来源：faq.md）。
"""


# 宽松模式模板（客服场景）：资料仅供参考，无关时允许常识回答
_RAG_RELAXED_TEMPLATE = """【参考资料（仅供参考，可能与本问题无关）】
以下是知识库检索到的片段（JSON 数组，每项含 content/source/score 字段）：

{contexts_json}

【用户问题】
{query}

【回答要求】
1. 若参考资料与用户问题相关：基于资料回答，并在关键信息后用括号标注来源文件名，例如：（来源：faq.md）。
2. 若参考资料与用户问题无关（如寒暄、一般性咨询、资料未覆盖）：可以基于你的常识自然、友好地回答，不要回复"暂无相关档案"。
3. 涉及具体政策/价格/库存等事实时，若不确认，如实说明不确定，不要编造精确数字。
"""


# 无可用资料时的兜底模板（严格模式：应回"暂无相关档案"）
_RAG_EMPTY_TEMPLATE = """【参考资料】
（无可用知识库片段）

【用户问题】
{query}

【回答要求（硬性规则，必须严格遵守）】
1. 没有参考资料时，请直接回复："暂无相关档案，建议联系人工客服。"
2. 严禁编造、臆测任何信息。
"""


# 无可用资料时的兜底模板（宽松模式：允许常识回答）
_RAG_RELAXED_EMPTY_TEMPLATE = """【参考资料】
（无可用知识库片段）

【用户问题】
{query}

【回答要求】
1. 没有参考资料，请基于你的常识自然、友好地回答用户。
2. 涉及具体政策/价格/库存等事实时，若不确认，如实说明不确定，不要编造精确数字。
"""


def build_rag_prompt(
    query: str,
    contexts: list[dict] | None,
    *,
    strict: bool = True,
) -> str:
    """构建 RAG 上下文 Prompt

    Args:
        query: 用户原始 query（预处理后的）
        contexts: RAG 检索 + rerank 后的精选片段列表
                  每项格式：{"content": str, "source": str, "score": float, ...}
                  为空列表或 None 表示无可用资料
        strict: True=严格模式（售后等需防幻觉的场景，未涵盖回"暂无相关档案"）；
                False=宽松模式（客服闲聊/一般咨询，资料无关时允许常识回答）

    Returns:
        拼好的 Prompt 文本，作为 extra_context 传给 BaseAgent._chat()
    """
    if not contexts:
        if strict:
            return _RAG_EMPTY_TEMPLATE.format(query=query or "")
        return _RAG_RELAXED_EMPTY_TEMPLATE.format(query=query or "")

    # 序列化 contexts 为 JSON（ensure_ascii=False 便于 LLM 读中文）
    # 同时过滤掉可能过长的字段（如 chunk_index），保留 content/source/score/rerank_score
    cleaned: list[dict[str, Any]] = []
    for c in contexts:
        item: dict[str, Any] = {
            "content": c.get("content", ""),
            "source": c.get("source", "未知"),
        }
        # 优先用 rerank_score（更准确的精筛分数），否则用 score
        if "rerank_score" in c:
            item["score"] = c["rerank_score"]
        elif "score" in c:
            item["score"] = c["score"]
        cleaned.append(item)

    try:
        contexts_json = json.dumps(cleaned, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"contexts 序列化失败，回退纯文本拼接: {e}")
        # 回退：每条片段拼成纯文本
        lines = []
        for i, c in enumerate(cleaned, 1):
            lines.append(f"[{i}] ({c.get('source', '未知')}) {c.get('content', '')}")
        contexts_json = "\n".join(lines)

    template = _RAG_TEMPLATE if strict else _RAG_RELAXED_TEMPLATE
    return template.format(
        contexts_json=contexts_json,
        query=query or "",
    )


def is_no_knowledge_response(text: str) -> bool:
    """判断 LLM 回复是否为"暂无相关档案"的兜底回答

    agent 侧可据此做后续处理（如引导用户转人工）。
    """
    if not text:
        return False
    keywords = ("暂无相关档案", "无相关档案", "建议联系人工客服")
    return any(k in text for k in keywords)

