from typing import List, Dict, Optional
import requests
from knowledge_agent.services.vector_db import search_knowledge, _get_embedding_func
from knowledge_agent.services.history_store import save_chat_record, build_history_context
from knowledge_agent.services.permission_store import get_user_all_categories
from knowledge_agent.services.chunk_score_stat import get_chunk_score
from knowledge_agent.services.rag_cache import search_with_cache, is_redis_available
from knowledge_agent.core.config import (
    LLM_API_URL,
    LLM_API_KEY,
    LLM_MODEL_NAME,
    LLM_TEMPERATURE,
)

# ── Harness 模块导入 ────────────────────────────────────────────
from knowledge_agent.services.harness.intent_classifier import classify_intent, get_intent_config
from knowledge_agent.services.harness.query_rewriter import rewrite_query
from knowledge_agent.services.harness.hybrid_retriever import bm25_search, reciprocal_rank_fusion
from knowledge_agent.services.harness.reranker import rerank

# 向量检索配置（旧流程保留）
TOP_K = 4
SIMILARITY_THRESHOLD = 0.2

# RAG 固定 Prompt 模板（防幻觉核心）
RAG_PROMPT_TEMPLATE = """你是跨境电商美妆企业的智能业务助手，你需要先判断用户提问的类型，然后选择对应的回答模式：

【判断规则】
- 如果用户提问是问候、寒暄、日常闲聊（如"你好"、"在吗"、"谢谢"、"今天天气怎么样"等），直接进入【模式一】
- 如果用户提问涉及跨境电商业务（运营、采购、物流、财务、客服、合规、平台规则等），进入【模式二】

【模式一：通用闲聊】
用自然、友好的方式回应用户，可以正常聊天、开玩笑、回答常识性问题。回答简洁亲切，并在末尾适当引导用户提出业务问题。不需要引用知识库来源。

【模式二：业务问答】
当用户提问涉及跨境电商业务时，严格遵守以下规则：
1. 所有回答内容只能来源于下方【企业知识库参考资料】，绝对禁止调用模型通用知识编造平台规则、运营流程、售后政策、收费标准；
2. 若参考资料为空或无匹配问题的相关内容，统一固定回复：「企业私有知识库未收录该问题相关运营资料，无法解答，请查阅最新跨境运营SOP文档或联系运营负责人」；
3. 回答逻辑清晰，分点罗列，贴合跨境电商实操场景，输出简洁可直接用于客服回复/运营复盘；
4. 回答结尾必须标注每条答案对应的文档来源（平台规则文档、客服话术、ERP操作手册、物流SOP、飞书报表规范等）。

{history_context}

【企业知识库参考资料】：
{context_content}

业务人员提问：{user_query}
"""


def build_rag_context(search_result: List[Dict]) -> str:
    """将向量检索返回的多条知识库文本拼接成完整上下文字符串"""
    context_lines = []
    for idx, item in enumerate(search_result, start=1):
        line = f"【资料{idx} | 来源文件：{item['source_file']}】\n{item['content']}"
        context_lines.append(line)
    return "\n\n------\n\n".join(context_lines)


def call_llm(prompt: str) -> str:
    """请求大模型 API，返回 AI 生成的回答文本"""
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": LLM_MODEL_NAME,
        "temperature": LLM_TEMPERATURE,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        resp = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        resp_data = resp.json()
        answer = resp_data["choices"][0]["message"]["content"].strip()
        return answer
    except Exception as e:
        error_msg = f"大模型调用失败：{e}"
        print(error_msg)
        return error_msg


def _get_user_permissions(user_id: Optional[str], filter_file: Optional[str] = None):
    """获取用户权限信息（公共方法，新旧流程共用）"""
    user_categories = None
    data_scope_map = {}
    if user_id:
        from knowledge_agent.services.user_store import get_user_categories
        base_cats = get_user_categories(user_id) or []
        perm_info = get_user_all_categories(user_id, base_cats)
        user_categories = perm_info["all_categories"]
        data_scope_map = perm_info.get("data_scope", {})
        print(f"用户 {user_id} 可访问板块：{user_categories}")
    return user_categories, data_scope_map


def _vector_search(query, user_categories, data_scope_map, filter_file, top_k, filter_category: Optional[str] = None):
    """执行向量检索（封装，新旧流程共用）"""
    embedding_model = _get_embedding_func()
    query_embedding = embedding_model.encode([query])[0]
    allowed_categories = user_categories
    if filter_category:
        if user_categories and filter_category not in user_categories:
            return [], "permission_filtered"
        allowed_categories = [filter_category]

    cache_result = search_with_cache(
        query=query,
        query_embedding=query_embedding,
        top_k=top_k,
        allowed_categories=allowed_categories,
        data_scope_map=data_scope_map,
        chroma_search_fn=lambda query, top_k, allowed_categories, data_scope_map: search_knowledge(
            query=query,
            top_k=top_k,
            filter_filename=filter_file,
            min_score=SIMILARITY_THRESHOLD,
            allowed_categories=allowed_categories,
            data_scope_map=data_scope_map
        )
    )
    return cache_result["results"] or [], cache_result["source"]


# ════════════════════════════════════════════════════════════════
# 旧版 RAG 流程（保留兼容，未集成 Harness）
# ════════════════════════════════════════════════════════════════

def rag_chat(
    user_question: str,
    filter_file: Optional[str] = None,
    user_id: Optional[str] = None
) -> Dict:
    """
    完整单轮 RAG 问答主流程（旧版，无 Harness）
    """
    print(f"开始处理用户提问：{user_question}")

    user_categories, data_scope_map = _get_user_permissions(user_id, filter_file)
    search_data, source = _vector_search(
        user_question, user_categories, data_scope_map, filter_file, TOP_K * 2
    )
    print(f"  检索来源: {source}, 命中 {len(search_data)} 条")

    # chunk 评分 rerank 加权
    if user_id and search_data:
        for item in search_data:
            chunk_id = item.get("chunk_id")
            if chunk_id:
                score = get_chunk_score(chunk_id)
                item["similarity_score"] = item["similarity_score"] * (1.0 + score * 0.3)
        search_data.sort(key=lambda x: x["similarity_score"], reverse=True)
        search_data = search_data[:TOP_K]

    history_context = ""
    if user_id:
        history_context = build_history_context(user_id)
        history_context = f"【历史对话上下文】\n{history_context}\n\n"

    context_str = build_rag_context(search_data)
    full_prompt = RAG_PROMPT_TEMPLATE.format(
        history_context=history_context,
        context_content=context_str,
        user_query=user_question
    )

    ai_response = call_llm(full_prompt)

    if user_id:
        save_chat_record(user_id, user_question, ai_response)

    reference_info = [
        {
            "chunk_id": item.get("chunk_id"),
            "source_file": item["source_file"],
            "content": item["content"],
            "similarity": item["similarity_score"],
            "category": item.get("category", "unknown")
        }
        for item in search_data
    ]

    return {
        "user_question": user_question,
        "ai_answer": ai_response,
        "reference_docs": reference_info
    }


# ════════════════════════════════════════════════════════════════
# Harness 增强版 RAG 流程（新主流程）
# ════════════════════════════════════════════════════════════════

def rag_chat_harness(
    user_question: str,
    filter_file: Optional[str] = None,
    filter_category: Optional[str] = None,
    user_id: Optional[str] = None
) -> Dict:
    """
    Harness 增强版 RAG 问答流程
    完整管线：意图识别 → 查询改写 → 混合检索 → RRF融合 → Cross-Encoder重排 → LLM生成
    """
    print(f"\n{'='*50}")
    print(f"[Harness] 用户提问：{user_question}")
    print(f"{'='*50}")

    # ── Step 0：获取用户权限 ────────────────────────────────────
    user_categories, data_scope_map = _get_user_permissions(user_id, filter_file)

    # ── Step 1：获取对话历史 ────────────────────────────────────
    history_context = ""
    history_text = ""
    if user_id:
        history_text = build_history_context(user_id)
        history_context = f"【历史对话上下文】\n{history_text}\n\n"

    # ── Step 2：意图识别 ───────────────────────────────────────
    intent_result = classify_intent(user_question, history_text)
    intent = intent_result.get("intent", "factual_qa")
    config = get_intent_config(intent)
    print(f"[Harness] 意图: {intent}, 配置: {config}")

    # ── Step 3：闲聊直接回复，跳过检索 ─────────────────────────
    if intent == "chitchat":
        chitchat_prompt = RAG_PROMPT_TEMPLATE.format(
            history_context=history_context,
            context_content="（无参考资料，用户为闲聊提问）",
            user_query=user_question
        )
        ai_response = call_llm(chitchat_prompt)
        if user_id:
            save_chat_record(user_id, user_question, ai_response)
        return {
            "user_question": user_question,
            "ai_answer": ai_response,
            "reference_docs": [],
            "intent": intent,
        }

    # ── Step 4：查询改写（多路检索） ───────────────────────────
    search_queries = [user_question]  # 原始查询始终保留
    if intent_result.get("needs_rewrite"):
        rewrite_result = rewrite_query(user_question, intent, history_text)
        rewritten = rewrite_result.get("rewritten_queries", [])
        for q in rewritten:
            if q != user_question:
                search_queries.append(q)
    print(f"[Harness] 检索查询({len(search_queries)}路): {search_queries}")

    # ── Step 5：多路混合检索（向量 + BM25 + RRF 融合） ────────
    all_candidates = {}

    for query in search_queries:
        # 5a. 向量检索（粗排，多取一些进精排）
        vector_results, source = _vector_search(
            query, user_categories, data_scope_map, filter_file,
            config["top_k"] * 3,
            filter_category=filter_category
        )
        print(f"  [{query[:15]}...] 向量检索({source}): {len(vector_results)} 条")

        # 5b. BM25 关键词检索（用向量检索的候选池做 BM25 打分）
        bm25_results = bm25_search(query, vector_results) if vector_results else []

        # 5c. RRF 融合排序
        fused = reciprocal_rank_fusion(
            vector_results, bm25_results,
            vector_weight=config["vector_w"],
            bm25_weight=config["bm25_w"]
        )

        # 多路结果合并（同一 chunk_id 保留最高分）
        for item in fused:
            cid = item.get("chunk_id")
            if not cid:
                continue
            if cid not in all_candidates or item.get("hybrid_score", 0) > all_candidates[cid].get("hybrid_score", 0):
                all_candidates[cid] = item

    # 取 Top-20 进入精排
    candidates = sorted(
        all_candidates.values(),
        key=lambda x: x.get("hybrid_score", 0),
        reverse=True
    )[:20]
    print(f"[Harness] 融合后候选: {len(candidates)} 条")

    # ── Step 6：Cross-Encoder 语义重排序 ────────────────────────
    reranked = rerank(user_question, candidates, top_k=config["top_k"])

    # ── Step 7：相关性阈值过滤 ─────────────────────────────────
    search_data = [
        item for item in reranked
        if item.get("rerank_score", 0) >= config["threshold"]
    ]
    print(f"[Harness] 精排后保留: {len(search_data)}/{len(reranked)} 条 (阈值={config['threshold']})")

    # ── Step 8：构建上下文 + LLM 生成 ──────────────────────────
    context_str = build_rag_context(search_data) if search_data else "（无匹配的知识库参考资料）"
    full_prompt = RAG_PROMPT_TEMPLATE.format(
        history_context=history_context,
        context_content=context_str,
        user_query=user_question
    )
    ai_response = call_llm(full_prompt)

    # ── Step 9：保存对话历史 ───────────────────────────────────
    if user_id:
        save_chat_record(user_id, user_question, ai_response)

    # ── Step 10：整理返回结构化数据 ─────────────────────────────
    reference_info = [
        {
            "chunk_id": item.get("chunk_id"),
            "source_file": item.get("source_file", "unknown"),
            "content": item.get("content", ""),
            "similarity": item.get("rerank_score", item.get("hybrid_score", 0)),
            "category": item.get("category", "unknown"),
        }
        for item in search_data
    ]

    print(f"[Harness] 完成，引用 {len(reference_info)} 条文档\n")

    return {
        "user_question": user_question,
        "ai_answer": ai_response,
        "reference_docs": reference_info,
        "intent": intent,
        "pipeline_trace": {
            "rewrite": search_queries,
            "recall_count": len(candidates),
            "rerank_kept": len(search_data),
        },
    }


if __name__ == "__main__":
    # 测试：Harness 增强版
    test_result = rag_chat_harness(
        "亚马逊新品上架广告预算投放标准与预警规则",
        user_id="admin"
    )
    print("===== AI业务回答 =====")
    print(test_result["ai_answer"])
    print("\n===== 回答引用企业知识库文档来源 =====")
    for ref in test_result["reference_docs"]:
        print(f"文档名称：{ref['source_file']}，相似度：{ref['similarity']:.4f}")
        print(f"对应资料片段：{ref['content'][:120]}...\n")
# ── 流式输出支持 ────────────────────────────────────────────────────────────────────────

# 闲聊关键词快速匹配（跳过 LLM 意图分类，直接走闲聊通道）
_CHITCHAT_KEYWORDS = [
    "你好", "hello", "hi", "在吗", "在不在", "嗨", "谢谢", "感谢", "ok", "好的",
    "嗯", "哈哈", "呵呵", "早上好", "下午好", "晚上好", "早安", "晚安", "再见",
    "你是谁", "介绍一下自己", "你能做什么", "帮我什么", "今天天气", "闲聊",
    "你叫什么", "厉害", "不错", "真棒", "真厉害",
]

def _is_chitchat_fast(query: str) -> bool:
    """关键词快速判断是否为闲聊，跳过 LLM 意图分类（节省一次 API 调用）"""
    q = query.strip().lower()
    if len(q) <= 8:  # 短句 + 命中关键词 → 闲聊
        for kw in _CHITCHAT_KEYWORDS:
            if kw in q:
                return True
    return False


def call_llm_stream(prompt: str):
    """
    流式请求大模型 API（SSE），逐 token 返回生成器
    OpenAI 兼容格式：data: {"choices":[{"delta":{"content":"..."}}]}
    """
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": LLM_MODEL_NAME,
        "temperature": LLM_TEMPERATURE,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True
    }
    try:
        import urllib.request
        import json as json_mod
        req = urllib.request.Request(
            LLM_API_URL,
            data=json_mod.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            buffer = ""
            while True:
                chunk = resp.read(1024)
                if not chunk:
                    break
                buffer += chunk.decode("utf-8", errors="replace")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line or line == "data: [DONE]":
                        if line == "data: [DONE]":
                            return
                        continue
                    if line.startswith("data: "):
                        try:
                            obj = json_mod.loads(line[6:])
                            delta = obj.get("choices", [{}])[0].get("delta", {})
                            token = delta.get("content", "")
                            if token:
                                yield token
                        except Exception:
                            pass
    except Exception as e:
        yield f"\n[大模型调用失败：{e}]"


async def rag_chat_harness_stream(
    user_question: str,
    filter_file: str = None,
    filter_category: str = None,
    user_id: str = None
):
    """
    流式 Harness RAG 问答：
    - 闲聊（快速关键词 or 意图分类）：直接流式输出
    - 业务问答：先检索（阻塞），再流式输出 LLM 答案
    Yields: (event_type, data) 元组
      event_type: "token" | "sources" | "done" | "error"
    """
    import json as json_mod
    print(f"\n{'='*50}\n[Stream] 用户提问：{user_question}\n{'='*50}")

    # ── Step 0：闲聊快速通道（关键词命中，跳过意图分类）──────────────
    if _is_chitchat_fast(user_question):
        print("[Stream] 关键词命中闲聊，跳过意图分类")
        user_categories, data_scope_map = _get_user_permissions(user_id, filter_file)
        history_context = ""
        if user_id:
            history_text = build_history_context(user_id)
            history_context = f"【历史对话上下文】\n{history_text}\n\n"
        prompt = RAG_PROMPT_TEMPLATE.format(
            history_context=history_context,
            context_content="（无参考资料，用户为闲聊提问）",
            user_query=user_question
        )
        full_answer = ""
        for token in call_llm_stream(prompt):
            full_answer += token
            yield ("token", token)
        if user_id:
            save_chat_record(user_id, user_question, full_answer)
        yield ("sources", [])
        yield ("done", {"intent": "chitchat"})
        return

    # ── Step 1：正常 Harness 管线（阻塞检索部分）──────────────────────
    user_categories, data_scope_map = _get_user_permissions(user_id, filter_file)
    history_context = ""
    history_text = ""
    if user_id:
        history_text = build_history_context(user_id)
        history_context = f"【历史对话上下文】\n{history_text}\n\n"

    intent_result = classify_intent(user_question, history_text)
    intent = intent_result.get("intent", "factual_qa")
    config = get_intent_config(intent)
    print(f"[Stream] 意图: {intent}")

    # 意图分类判定为闲聊
    if intent == "chitchat":
        prompt = RAG_PROMPT_TEMPLATE.format(
            history_context=history_context,
            context_content="（无参考资料，用户为闲聊提问）",
            user_query=user_question
        )
        full_answer = ""
        for token in call_llm_stream(prompt):
            full_answer += token
            yield ("token", token)
        if user_id:
            save_chat_record(user_id, user_question, full_answer)
        yield ("sources", [])
        yield ("done", {"intent": intent})
        return

    # 业务问答：执行检索
    search_queries = [user_question]
    if intent_result.get("needs_rewrite"):
        rewrite_result = rewrite_query(user_question, intent, history_text)
        for q in rewrite_result.get("rewritten_queries", []):
            if q != user_question:
                search_queries.append(q)

    all_candidates = {}
    for query in search_queries:
        vector_results, source = _vector_search(
            query, user_categories, data_scope_map, filter_file, config["top_k"] * 3,
            filter_category=filter_category
        )
        bm25_results = bm25_search(query, vector_results) if vector_results else []
        fused = reciprocal_rank_fusion(
            vector_results, bm25_results,
            vector_weight=config["vector_w"], bm25_weight=config["bm25_w"]
        )
        for item in fused:
            cid = item.get("chunk_id")
            if cid and (cid not in all_candidates or item.get("hybrid_score", 0) > all_candidates[cid].get("hybrid_score", 0)):
                all_candidates[cid] = item

    candidates = sorted(all_candidates.values(), key=lambda x: x.get("hybrid_score", 0), reverse=True)[:20]
    reranked = rerank(user_question, candidates, top_k=config["top_k"])
    search_data = [item for item in reranked if item.get("rerank_score", 0) >= config["threshold"]]

    context_str = build_rag_context(search_data) if search_data else "（无匹配的知识库参考资料）"
    prompt = RAG_PROMPT_TEMPLATE.format(
        history_context=history_context,
        context_content=context_str,
        user_query=user_question
    )

    # 流式输出 LLM 答案
    full_answer = ""
    for token in call_llm_stream(prompt):
        full_answer += token
        yield ("token", token)

    if user_id:
        save_chat_record(user_id, user_question, full_answer)

    reference_info = [
        {
            "source_file": item.get("source_file", "unknown"),
            "content": item.get("content", ""),
            "similarity": item.get("rerank_score", 0),
            "category": item.get("category", "unknown"),
        }
        for item in search_data
    ]
    yield ("sources", reference_info)
    yield ("done", {"intent": intent})


if __name__ == "__main__":
    test_result = rag_chat_harness(
        "亚马逊新品上架广告预算投放标准与预警规则",
        user_id="admin"
    )
    print("===== AI业务回答 =====")
    print(test_result["ai_answer"])
    for ref in test_result["reference_docs"]:
        print(f"文档：{ref['source_file']}，相似度：{ref['similarity']:.4f}")
