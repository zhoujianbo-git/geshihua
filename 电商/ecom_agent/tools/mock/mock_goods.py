"""商品 Mock 接口

模拟电商商品查询/搜索，供 Agent 调试使用。
参考 docs/大纲.md 阶段 2.4b。
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any, Optional

from core.exceptions import ToolError


# 模拟商品种子数据
_MOCK_GOODS_SEED: list[dict[str, Any]] = [
    {
        "sku": "SKU-A01",
        "name": "无线蓝牙耳机",
        "category": "数码",
        "price": 299.00,
        "stock": 100,
        "status": "on_sale",  # on_sale / sold_out / off_shelf
        "description": "主动降噪，长续航",
    },
    {
        "sku": "SKU-B02",
        "name": "机械键盘",
        "category": "数码",
        "price": 699.00,
        "stock": 50,
        "status": "on_sale",
        "description": "红轴，背光",
    },
    {
        "sku": "SKU-B03",
        "name": "鼠标垫",
        "category": "配件",
        "price": 600.00,
        "stock": 200,
        "status": "on_sale",
        "description": "大尺寸，防滑",
    },
    {
        "sku": "SKU-C01",
        "name": "手机壳",
        "category": "配件",
        "price": 99.90,
        "stock": 0,
        "status": "sold_out",
        "description": "适配多型号",
    },
]


class MockGoodsClient:
    """商品 Mock 客户端

    每个实例独立持有商品数据，测试间互不影响。
    """

    def __init__(
        self,
        *,
        latency: float = 0.0,
        seed: Optional[list[dict[str, Any]]] = None,
    ):
        self._latency = latency
        self._goods: list[dict[str, Any]] = copy.deepcopy(
            seed if seed is not None else _MOCK_GOODS_SEED
        )

    async def _delay(self) -> None:
        if self._latency > 0:
            await asyncio.sleep(self._latency)

    async def get_goods(self, sku: str) -> dict[str, Any]:
        """查询单个商品"""
        await self._delay()
        if not sku:
            raise ToolError("sku 不能为空", tool_name="mock_goods")
        for g in self._goods:
            if g["sku"] == sku:
                return copy.deepcopy(g)
        raise ToolError(f"商品不存在: {sku}", tool_name="mock_goods")

    async def search_goods(
        self,
        keyword: Optional[str] = None,
        category: Optional[str] = None,
        *,
        on_sale_only: bool = False,
    ) -> list[dict[str, Any]]:
        """搜索商品

        Args:
            keyword: 关键词（匹配 name / description）
            category: 类目精确匹配
            on_sale_only: 仅返回在售商品
        """
        await self._delay()
        result = []
        for g in self._goods:
            if keyword:
                kw = keyword.lower()
                if kw not in g["name"].lower() and kw not in g.get("description", "").lower():
                    continue
            if category and g["category"] != category:
                continue
            if on_sale_only and g["status"] != "on_sale":
                continue
            result.append(copy.deepcopy(g))
        return result

    async def get_stock(self, sku: str) -> int:
        """查询库存"""
        await self._delay()
        goods = await self.get_goods(sku)
        return goods["stock"]
