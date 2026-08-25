"""Mock 数据客户端：订单 / 商品

参考 docs/大纲.md 阶段 2.4b。
"""

from .mock_order import MockOrderClient
from .mock_goods import MockGoodsClient

__all__ = ["MockOrderClient", "MockGoodsClient"]
