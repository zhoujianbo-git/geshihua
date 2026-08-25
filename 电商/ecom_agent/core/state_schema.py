from typing import Annotated, Any, Optional, TypedDict

from langgraph.graph.message import add_messages


class EcomState(TypedDict, total=False):
    """电商 Agent 全局状态

    LangGraph 各节点共享此结构，通过 add_messages reducer 自动累积消息。
    """

    # 会话标识
    user_id: str
    session_id: str

    # 消息历史（reducer：追加而非覆盖）
    messages: Annotated[list, add_messages]

    # 意图识别与路由
    intent: Optional[str]
    routed_agent: Optional[str]

    # 业务数据
    order_info: Optional[dict[str, Any]]
    cart: list[dict[str, Any]]
    aftersale_ticket: Optional[dict[str, Any]]

    # 风控与人工介入
    risk_flag: bool
    handoff_to_human: bool
    handoff_reason: Optional[str]

    # N8n 工作流联动
    n8n_workflow_id: Optional[str]
    n8n_callback_token: Optional[str]

    # 扩展字段
    metadata: dict[str, Any]


def default_state(user_id: str, session_id: str) -> EcomState:
    """生成空白电商状态，供新会话使用"""
    return EcomState(
        user_id=user_id,
        session_id=session_id,
        messages=[],
        intent=None,
        routed_agent=None,
        order_info=None,
        cart=[],
        aftersale_ticket=None,
        risk_flag=False,
        handoff_to_human=False,
        handoff_reason=None,
        n8n_workflow_id=None,
        n8n_callback_token=None,
        metadata={},
    )
