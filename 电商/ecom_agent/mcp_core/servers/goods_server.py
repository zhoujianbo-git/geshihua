"""商品工具 MCP server

封装 MockGoodsClient，通过 MCP 协议暴露 3 个工具：
    - get_goods(sku) -> dict
    - search_goods(keyword?, category?, on_sale_only?) -> list[dict]
    - check_stock(sku) -> int

工具名映射：check_stock -> MockGoodsClient.get_stock

启动：
    python -m mcp_core.servers.goods_server
"""
from __future__ import annotations

from typing import Any, Optional

try:
    # 真实运行时：pip 装的 mcp SDK 可用且未被本地 mcp 包屏蔽
    from mcp.server.fastmcp import FastMCP
except ImportError:  # pragma: no cover - 本地 mcp 包屏蔽 SDK 的兜底
    # 测试环境下本地 mcp/ 包与 pip 的 mcp SDK 同名，会屏蔽 SDK，
    # 导致 `from mcp.server.fastmcp import FastMCP` 失败。
    # 此处提供一个 no-op 占位 FastMCP，仅保证模块可导入、`@mcp.tool()`
    # 装饰器返回原函数、_impl 业务函数可被测试直接调用。
    # 真实 MCP 协议注册与 run() 仅在 SDK 可用时可用。
    class FastMCP:  # type: ignore[no-redef]
        """FastMCP 占位实现（SDK 不可用时使用，仅保证可导入与可测）"""

        def __init__(self, name: str = "") -> None:
            self.name = name

        def tool(self, *args: Any, **kwargs: Any):
            # 兼容 @mcp.tool 与 @mcp.tool(...) 两种写法
            if len(args) == 1 and callable(args[0]) and not kwargs:
                return args[0]

            def decorator(func):
                return func

            return decorator

        def run(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError(
                "FastMCP SDK 不可用（本地 mcp 包屏蔽了 SDK），无法启动 MCP server"
            )


from tools.mock.mock_goods import MockGoodsClient

mcp = FastMCP("goods")

# 模块级 client 实例（可被 set_goods_client 替换，便于测试注入）
_goods_client: Optional[MockGoodsClient] = None


def _get_client() -> MockGoodsClient:
    global _goods_client
    if _goods_client is None:
        _goods_client = MockGoodsClient()
    return _goods_client


def set_goods_client(client: Optional[MockGoodsClient]) -> None:
    """注入自定义 client（测试用）；传 None 重置为默认"""
    global _goods_client
    _goods_client = client


async def get_goods_impl(sku: str) -> dict[str, Any]:
    """查询单个商品详情"""
    return await _get_client().get_goods(sku)


async def search_goods_impl(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    *,
    on_sale_only: bool = False,
) -> list[dict[str, Any]]:
    """搜索商品"""
    return await _get_client().search_goods(keyword, category, on_sale_only=on_sale_only)


async def check_stock_impl(sku: str) -> int:
    """查询商品库存（底层映射到 MockGoodsClient.get_stock）"""
    return await _get_client().get_stock(sku)


@mcp.tool()
async def get_goods(sku: str) -> dict[str, Any]:
    """查询单个商品详情

    Args:
        sku: 商品 SKU 编号，如 SKU-A01
    """
    return await get_goods_impl(sku)


@mcp.tool()
async def search_goods(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    on_sale_only: bool = False,
) -> list[dict[str, Any]]:
    """搜索商品

    Args:
        keyword: 关键词（匹配名称/描述）
        category: 类目精确匹配
        on_sale_only: 是否仅返回在售商品
    """
    return await search_goods_impl(keyword, category, on_sale_only=on_sale_only)


@mcp.tool()
async def check_stock(sku: str) -> int:
    """查询商品库存

    Args:
        sku: 商品 SKU 编号
    """
    return await check_stock_impl(sku)


if __name__ == "__main__":
    mcp.run()
