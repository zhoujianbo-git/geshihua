"""
MCP 工具注册初始化
在应用启动时将所有 Harness 模块注册到调度中心
"""

from knowledge_agent.services.harness.mcp_dispatcher import MCPDispatcher, ToolDefinition
from knowledge_agent.services.harness.intent_classifier import classify_intent
from knowledge_agent.services.harness.query_rewriter import rewrite_query
from knowledge_agent.services.harness.hybrid_retriever import bm25_search, reciprocal_rank_fusion
from knowledge_agent.services.harness.reranker import rerank

# 全局调度中心单例
dispatcher = MCPDispatcher()


def init_mcp_tools():
    """
    启动时注册所有 Harness MCP 工具
    在 app.py 的 lifespan 中调用此函数
    """

    # 1. 意图识别
    dispatcher.register(ToolDefinition(
        name="intent_classify",
        description="对用户提问进行意图分类（7类），返回意图类型和检索策略",
        input_schema={
            "type": "object",
            "properties": {
                "query":   {"type": "string", "description": "用户原始提问"},
                "history": {"type": "string", "description": "对话历史", "default": ""},
            },
            "required": ["query"],
        },
        handler=classify_intent,
        timeout=10.0,
        retry=1,
    ))

    # 2. 查询改写
    dispatcher.register(ToolDefinition(
        name="query_rewrite",
        description="将口语化查询改写为检索友好的规范查询，并扩展关键词",
        input_schema={
            "type": "object",
            "properties": {
                "query":   {"type": "string", "description": "用户提问"},
                "intent":  {"type": "string", "description": "意图分类结果"},
                "history": {"type": "string", "description": "对话历史", "default": ""},
            },
            "required": ["query", "intent"],
        },
        handler=rewrite_query,
        timeout=10.0,
    ))

    # 3. BM25 关键词检索
    dispatcher.register(ToolDefinition(
        name="bm25_search",
        description="BM25 关键词检索，适合精确术语/SKU/文件名匹配",
        input_schema={
            "type": "object",
            "properties": {
                "query":  {"type": "string", "description": "检索查询"},
                "chunks": {"type": "array",  "description": "候选 chunk 列表"},
            },
            "required": ["query", "chunks"],
        },
        handler=bm25_search,
        timeout=5.0,
    ))

    # 4. RRF 融合排序
    dispatcher.register(ToolDefinition(
        name="rrf_fusion",
        description="Reciprocal Rank Fusion 融合排序（向量 + BM25 双路合并）",
        input_schema={
            "type": "object",
            "properties": {
                "vector_results": {"type": "array",  "description": "向量检索结果"},
                "bm25_results":   {"type": "array",  "description": "BM25 检索结果"},
                "vector_weight":  {"type": "number", "default": 0.6},
                "bm25_weight":    {"type": "number", "default": 0.4},
            },
            "required": ["vector_results", "bm25_results"],
        },
        handler=reciprocal_rank_fusion,
        timeout=5.0,
    ))

    # 5. Cross-Encoder 语义重排序
    dispatcher.register(ToolDefinition(
        name="rerank",
        description="Cross-Encoder 语义重排序（BAAI/bge-reranker-v2-m3）",
        input_schema={
            "type": "object",
            "properties": {
                "query":      {"type": "string",  "description": "用户原始提问"},
                "candidates": {"type": "array",   "description": "粗排候选列表"},
                "top_k":      {"type": "integer", "description": "保留条数", "default": 4},
            },
            "required": ["query", "candidates"],
        },
        handler=rerank,
        timeout=15.0,
    ))

    total = len(dispatcher.list_tools())
    print(f"[MCP] 初始化完成，共注册 {total} 个工具")
