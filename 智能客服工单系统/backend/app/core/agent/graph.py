"""LangGraph 状态图：用户提问 → 自动回复 / 建工单（M3 落地）。

节点（M3 实现，当前为骨架）：
    retrieve → confidence_check → (auto_reply | create_ticket)

对应开发流程路线图的 Agent 编排图。
"""
from __future__ import annotations

from app.core.agent.state import TicketState


# ---------------------------------------------------------------------------
# 节点函数（M3 填充实现）
# ---------------------------------------------------------------------------


def node_retrieve(state: TicketState) -> dict:
    """节点1: 混合检索。"""
    raise NotImplementedError("M3 实现：调用 hybrid_retrieve")


def node_confidence_check(state: TicketState) -> dict:
    """节点2: 置信度判断 → 分流。"""
    raise NotImplementedError("M3 实现：BR-1 阈值分流")


def node_generate_answer(state: TicketState) -> dict:
    """节点3: 生成自动回复。"""
    raise NotImplementedError("M3 实现：调用 generate_answer")


def node_classify_intent(state: TicketState) -> dict:
    """节点4: 意图分类（转人工时）。"""
    raise NotImplementedError("M3 实现：调用 classify prompt")


def node_create_ticket(state: TicketState) -> dict:
    """节点5: 建工单。"""
    raise NotImplementedError("M3 实现：调用 ticket service")


def build_graph():
    """构建状态图（M3 填充）。"""
    raise NotImplementedError("M3 实现：StateGraph 编排")
