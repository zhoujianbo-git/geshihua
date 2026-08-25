"""业务 Agent 集合

目录结构：
- base_agent.py: 抽象基类
- 路由Agent: 意图路由
- 客服Agent: 客服咨询
- 订单Agent: 订单查询
- 售后Agent: 售后工单
- 风控Agent: 风控拦截
- 运营Agent: 运营扩展（文案/数据分析，本期占位）
"""

from .base_agent import BaseAgent, extract_order_id, _normalize_msg
from .路由Agent.intent_router import RouterAgent, INTENTS
from .客服Agent.customer_service import ServiceAgent
from .订单Agent.order_query import OrderQueryAgent
from .售后Agent.after_sale_service import AftersaleAgent, AFTERSALE_WORKFLOW_ID
from .风控Agent.risk_control import RiskControlAgent, LARGE_ORDER_THRESHOLD

__all__ = [
    "BaseAgent", "extract_order_id", "_normalize_msg",
    "RouterAgent", "INTENTS",
    "ServiceAgent",
    "OrderQueryAgent",
    "AftersaleAgent", "AFTERSALE_WORKFLOW_ID",
    "RiskControlAgent", "LARGE_ORDER_THRESHOLD",
]
