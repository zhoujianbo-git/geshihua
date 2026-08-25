"""电商 Agent 图注册表

把所有业务 Agent 注册进 GraphFactory，构建完整对话链路：

    用户消息 → router → (service|order_query|aftersale|risk_control|sync|end) → END

MCP 调度中心与图生命周期绑定：
    build_graph 创建并启动 dispatch，注入所有 Agent
    shutdown 关闭 dispatch
"""
from __future__ import annotations

from typing import Any, Optional

from langgraph.graph import END

from agents.售后Agent.after_sale_service import AftersaleAgent
from agents.客服Agent.customer_service import ServiceAgent
from agents.订单Agent.order_query import OrderQueryAgent
from agents.风控Agent.risk_control import RiskControlAgent
from agents.路由Agent.intent_router import RouterAgent
from agents.同步Agent.sync_agent import SyncAgent
from core.graph_factory import GraphFactory
from core.state_schema import EcomState
from llm_adapter.llm_base import LLMBase
from mcp_core.dispatch_center import MCPDispatchCenter


async def end_node(state: EcomState) -> dict[str, Any]:
    """结束节点：输出告别语"""
    return {"messages": [{"role": "assistant", "content": "感谢您的咨询，再见！"}]}


def route_by_intent(state: EcomState) -> str:
    """路由函数：根据 state.intent 返回下一节点名"""
    intent = state.get("intent") or "service"
    valid = {"service", "order_query", "aftersale", "risk_control", "sync", "end"}
    return intent if intent in valid else "service"


# 全局单例
_default_graph: Optional[Any] = None
_dispatch: Optional[MCPDispatchCenter] = None


async def build_graph(
    llm: Optional[LLMBase] = None,
    mcp: Optional[MCPDispatchCenter] = None,
    *,
    factory: Optional[GraphFactory] = None,
) -> Any:
    """构建电商 Agent 对话图

    Args:
        llm: LLM 实例（可注入便于测试）
        mcp: MCP 调度中心（不传则从配置创建并启动）
        factory: GraphFactory 实例（不传则新建）

    Returns:
        编译后的 LangGraph 可执行图
    """
    global _dispatch
    f = factory or GraphFactory()

    if mcp is None:
        _dispatch = MCPDispatchCenter.from_config()
        await _dispatch.start()
    else:
        _dispatch = mcp

    # 实例化所有 Agent（共享 llm 与 mcp）
    router = RouterAgent(llm=llm)
    service_agent = ServiceAgent(llm=llm, mcp=_dispatch)
    order_query = OrderQueryAgent(llm=llm, mcp=_dispatch)
    aftersale = AftersaleAgent(llm=llm, mcp=_dispatch)
    risk_control = RiskControlAgent(llm=llm, mcp=_dispatch)
    sync = SyncAgent(llm=llm, mcp=_dispatch)

    f.register_node("router", router.run)
    f.register_node("service", service_agent.run)
    f.register_node("order_query", order_query.run)
    f.register_node("aftersale", aftersale.run)
    f.register_node("risk_control", risk_control.run)
    f.register_node("sync", sync.run)
    f.register_node("end", end_node)

    f.set_entry("router")

    f.add_conditional_edge("router", route_by_intent, {
        "service": "service",
        "order_query": "order_query",
        "aftersale": "aftersale",
        "risk_control": "risk_control",
        "sync": "sync",
        "end": "end",
    })

    for node in ("service", "order_query", "aftersale", "risk_control", "sync", "end"):
        f.add_edge(node, END)

    return f.build()


async def get_default_graph() -> Any:
    """获取全局默认编译图（懒加载）"""
    global _default_graph
    if _default_graph is None:
        _default_graph = await build_graph()
    return _default_graph


async def shutdown() -> None:
    """应用关闭时调用：关闭 MCP 调度中心"""
    global _dispatch, _default_graph
    if _dispatch is not None:
        await _dispatch.stop()
        _dispatch = None
    _default_graph = None
