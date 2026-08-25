from typing import List, Dict
# 导入向量检索函数，召回知识库片段
from vector_store_server.vector_db_api import search_knowledge
# 大模型请求库（兼容DeepSeek、OpenAI、本地Ollama等标准接口）
import requests
import json
from chat_history.history_store import get_user_history, save_chat_record, build_history_context
# ===================== 全局配置（统一修改，不用到处改参数） =====================
# 向量检索配置
TOP_K = 4                # 每次问答召回4段最相似文本块
SIMILARITY_THRESHOLD = 1.2  # 相似度阈值，距离超过该值视为无关内容直接丢弃
# LLM大模型接口配置（兼容所有OpenAI格式API）
LLM_API_URL = "http://127.0.0.1:9000/v1/chat/completions"
LLM_API_KEY = "sk-xxxxxxxx"  # 填入你的 LLM 接口 Key（本地服务可留空）
LLM_MODEL_NAME = "deepseek-chat"
LLM_TEMPERATURE = 0.1  # 越低，AI越严谨，减少编造内容（RAG场景建议0~0.3）
# ===================== 跨境电商RAG固定Prompt模板（防幻觉核心，匹配业务场景） =====================
RAG_PROMPT_TEMPLATE = """
你是跨境电商专属智能业务助手，仅依托企业内部私有知识库资料回答运营、采购、物流、财务、客服相关问题，请严格遵守4条硬性规则：
1. 所有回答内容只能来源于下方【企业知识库参考资料】，绝对禁止调用模型通用知识编造平台规则、运营流程、售后政策、收费标准；
2. 若参考资料无匹配问题的相关内容，统一固定回复：「企业私有知识库未收录该问题相关运营资料，无法解答，请查阅最新跨境运营SOP文档或联系运营负责人」；
3. 回答逻辑清晰，分点罗列，贴合跨境电商实操场景，输出简洁可直接用于客服回复/运营复盘；
4. 回答结尾必须标注每条答案对应的文档来源（平台规则文档、客服话术、ERP操作手册、物流SOP、飞书报表规范等）。

【企业知识库参考资料】：
{context_content}

业务人员提问：{user_query}
"""

def build_rag_context(search_result: List[Dict]) -> str:
    """
    将向量检索返回的多条知识库文本拼接成完整上下文字符串，供Prompt使用
    :param search_result: search_knowledge返回的格式化知识库列表
    :return: 拼接好的带文档来源的完整参考文本
    """
    context_lines = []
    for idx, item in enumerate(search_result, start=1):
        line = f"【资料{idx} | 来源文件：{item['source_file']}】\n{item['content']}"
        context_lines.append(line)
    # 多条资料用分割线隔开
    full_context = "\n\n------\n\n".join(context_lines)
    return full_context
def call_llm(prompt: str) -> str:
    """
    请求大模型API，返回AI生成的回答文本
    :param prompt: 组装完成的完整提示词
    :return: LLM输出答案字符串
    """
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": LLM_MODEL_NAME,
        "temperature": LLM_TEMPERATURE,
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    try:
        resp = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()  # 请求异常直接抛错
        resp_data = resp.json()
        # 提取模型输出内容
        answer = resp_data["choices"][0]["message"]["content"].strip()
        return answer
    except Exception as e:
        error_msg = f"大模型调用失败：{str(e)}"
        print(error_msg)
        return error_msg

def rag_chat(user_question: str, filter_file: str = None) -> Dict:
    """
    完整单轮RAG问答主流程
    :param user_question: 用户原始提问
    :param filter_file: 可选，限定仅检索某一个PDF文档（不传则全局检索所有知识库）
    :return: 结构化结果：用户问题、AI回答、用到的参考资料列表
    """
    print(f"开始处理用户提问：{user_question}")
    # ========== 1. 向量库检索相似知识库片段 ==========
    search_data = search_knowledge(
        query=user_question,
        top_k=TOP_K,
        filter_filename=filter_file,
        min_score=SIMILARITY_THRESHOLD
    )

    # ========== 2. 无匹配知识库，直接返回提示 ==========
    if len(search_data) == 0:
        return {
            "user_question": user_question,
            "ai_answer": "当前知识库未查询到相关内容，无法解答该问题",
            "reference_docs": []
        }

    # ========== 3. 拼接检索到的上下文，填充Prompt模板 ==========
    context_str = build_rag_context(search_data)
    full_prompt = RAG_PROMPT_TEMPLATE.format(
        context_content=context_str,
        user_query=user_question
    )

    # ========== 4. 调用大模型生成答案 ==========
    ai_response = call_llm(full_prompt)

    # ========== 5. 整理返回结构化数据 ==========
    reference_info = [
        {
            "source_file": item["source_file"],
            "content": item["content"],
            "similarity": item["similarity_distance"]
        }
        for item in search_data
    ]

    return {
        "user_question": user_question,
        "ai_answer": ai_response,
        "reference_docs": reference_info
    }
if __name__ == "__main__":
    # 测试1：全局检索全库，咨询亚马逊广告运营规则
    test_result = rag_chat("亚马逊新品上架广告预算投放标准与预警规则")
    print("===== AI业务回答 =====")
    print(test_result["ai_answer"])
    print("\n===== 回答引用企业知识库文档来源 =====")
    for ref in test_result["reference_docs"]:
        print(f"文档名称：{ref['source_file']}，向量相似度距离：{ref['similarity_distance']:.4f}")
        print(f"对应资料片段：{ref['content'][:120]}...\n")
