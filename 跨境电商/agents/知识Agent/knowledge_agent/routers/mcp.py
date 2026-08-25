"""
MCP API 路由
提供工具列表、单工具调用、调用链编排、监控指标等接口
"""

from fastapi import APIRouter
from knowledge_agent.services.harness.mcp_init import dispatcher

router = APIRouter()


@router.get("/mcp/tools")
async def list_mcp_tools():
    """列出所有已注册的 MCP 工具及其 Schema"""
    return {"code": 200, "data": dispatcher.list_tools()}


@router.post("/mcp/tools/call")
async def call_mcp_tool(body: dict):
    """调用指定 MCP 工具"""
    tool_name = body.get("tool")
    args = body.get("args", {})
    try:
        result = dispatcher.call(tool_name, args)
        return {"code": 200, "data": result}
    except Exception as e:
        return {"code": 500, "msg": str(e)}


@router.post("/mcp/chain/execute")
async def execute_chain(body: dict):
    """执行工具调用链（编排多步骤）"""
    chain = body.get("chain", [])
    try:
        result = dispatcher.execute_chain(chain)
        return {"code": 200, "data": result}
    except Exception as e:
        return {"code": 500, "msg": str(e)}


@router.get("/mcp/metrics")
async def get_mcp_metrics():
    """获取所有工具的调用统计和性能指标"""
    return {"code": 200, "data": dispatcher.get_metrics()}


@router.get("/mcp/traces")
async def get_mcp_traces(last_n: int = 50):
    """获取最近 N 条调用追踪"""
    return {"code": 200, "data": dispatcher.get_traces(last_n)}
