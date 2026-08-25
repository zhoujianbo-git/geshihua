"""订单 Mock 接口

模拟电商订单查询/状态流转，供 Agent 调试使用。
本期不对接真实电商 API，先用 Mock 跑通链路。
参考 docs/大纲.md 阶段 2.4b。
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any, Optional

from core.exceptions import ToolError


# 模拟订单种子数据（模块级常量，实例化时深拷贝避免污染）
_MOCK_ORDERS_SEED: dict[str, dict[str, Any]] = {
    "ORD20240001": {
        "order_id": "ORD20240001",
        "user_id": "U10001",
        "status": "paid",  # pending/paid/shipped/completed/refunded/cancelled
        "amount": 299.00,
        "currency": "CNY",
        "items": [
            {"sku": "SKU-A01", "name": "无线蓝牙耳机", "qty": 1, "price": 299.00},
        ],
        "address": "北京市朝阳区xx路1号",
        "logistics_no": "SF1234567890",
        "created_at": "2024-12-01 10:00:00",
        "paid_at": "2024-12-01 10:01:00",
        "shipped_at": "2024-12-02 09:00:00",
    },
    "ORD20240002": {
        "order_id": "ORD20240002",
        "user_id": "U10001",
        "status": "shipped",
        "amount": 1299.00,
        "currency": "CNY",
        "items": [
            {"sku": "SKU-B02", "name": "机械键盘", "qty": 1, "price": 699.00},
            {"sku": "SKU-B03", "name": "鼠标垫", "qty": 1, "price": 600.00},
        ],
        "address": "北京市朝阳区xx路1号",
        "logistics_no": "SF9876543210",
        "created_at": "2024-12-10 14:30:00",
        "paid_at": "2024-12-10 14:31:00",
        "shipped_at": "2024-12-11 08:00:00",
    },
    "ORD20240003": {
        "order_id": "ORD20240003",
        "user_id": "U10002",
        "status": "pending",
        "amount": 99.90,
        "currency": "CNY",
        "items": [
            {"sku": "SKU-C01", "name": "手机壳", "qty": 1, "price": 99.90},
        ],
        "address": "上海市浦东新区yy路2号",
        "logistics_no": "",
        "created_at": "2024-12-15 09:00:00",
        "paid_at": "",
        "shipped_at": "",
    },
}


# 合法状态流转
_VALID_TRANSITIONS: dict[str, list[str]] = {
    "pending": ["paid", "cancelled"],
    "paid": ["shipped", "refunded", "cancelled"],
    "shipped": ["completed", "refunded"],
    "completed": ["refunded"],
    "refunded": [],
    "cancelled": [],
}


class MockOrderClient:
    """订单 Mock 客户端

    每个实例独立持有订单数据，测试间互不影响。
    """

    def __init__(
        self,
        *,
        latency: float = 0.0,
        seed: Optional[dict[str, dict[str, Any]]] = None,
    ):
        self._latency = latency
        self._orders: dict[str, dict[str, Any]] = copy.deepcopy(
            seed if seed is not None else _MOCK_ORDERS_SEED
        )

    async def _delay(self) -> None:
        if self._latency > 0:
            await asyncio.sleep(self._latency)

    async def get_order(self, order_id: str) -> dict[str, Any]:
        """查询单个订单"""
        await self._delay()
        if not order_id:
            raise ToolError("order_id 不能为空", tool_name="mock_order")
        order = self._orders.get(order_id)
        if order is None:
            raise ToolError(f"订单不存在: {order_id}", tool_name="mock_order")
        return copy.deepcopy(order)

    async def list_orders_by_user(self, user_id: str) -> list[dict[str, Any]]:
        """按用户查询订单列表（按创建时间倒序）"""
        await self._delay()
        if not user_id:
            raise ToolError("user_id 不能为空", tool_name="mock_order")
        orders = [
            copy.deepcopy(o)
            for o in self._orders.values()
            if o["user_id"] == user_id
        ]
        orders.sort(key=lambda o: o.get("created_at", ""), reverse=True)
        return orders

    async def update_status(self, order_id: str, status: str) -> dict[str, Any]:
        """更新订单状态

        非法状态流转会抛 ToolError。
        """
        await self._delay()
        if not order_id:
            raise ToolError("order_id 不能为空", tool_name="mock_order")
        if not status:
            raise ToolError("status 不能为空", tool_name="mock_order")

        order = self._orders.get(order_id)
        if order is None:
            raise ToolError(f"订单不存在: {order_id}", tool_name="mock_order")

        current = order["status"]
        if status not in _VALID_TRANSITIONS.get(current, []):
            raise ToolError(
                f"订单状态流转非法: {current} -> {status}",
                tool_name="mock_order",
            )
        order["status"] = status
        return copy.deepcopy(order)
