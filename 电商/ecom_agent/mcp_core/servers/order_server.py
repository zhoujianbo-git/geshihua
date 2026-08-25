"""订单工具 MCP server

封装 MockOrderClient，通过 MCP 协议暴露 3 个工具：
    - get_order(order_id) -> dict
    - list_orders(user_id) -> list[dict]
    - update_status(order_id, status) -> dict

工具名映射：list_orders -> MockOrderClient.list_orders_by_user

启动：
    python -m mcp_core.servers.order_server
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


from tools.mock.mock_order import MockOrderClient

mcp = FastMCP("order")

# 模块级 client 实例（可被 set_order_client 替换，便于测试注入）
_order_client: Optional[MockOrderClient] = None


def _get_client() -> MockOrderClient:
    global _order_client
    if _order_client is None:
        _order_client = MockOrderClient()
    return _order_client


def set_order_client(client: Optional[MockOrderClient]) -> None:
    """注入自定义 client（测试用）；传 None 重置为默认"""
    global _order_client
    _order_client = client


async def get_order_impl(order_id: str) -> dict[str, Any]:
    """查询订单详情"""
    return await _get_client().get_order(order_id)


async def list_orders_impl(user_id: str) -> list[dict[str, Any]]:
    """查询用户订单列表"""
    return await _get_client().list_orders_by_user(user_id)


async def update_status_impl(order_id: str, status: str) -> dict[str, Any]:
    """更新订单状态"""
    return await _get_client().update_status(order_id, status)


@mcp.tool()
async def get_order(order_id: str) -> dict[str, Any]:
    """查询订单详情

    Args:
        order_id: 订单号，格式 ORD20240001
    """
    return await get_order_impl(order_id)


@mcp.tool()
async def list_orders(user_id: str) -> list[dict[str, Any]]:
    """查询用户订单列表

    Args:
        user_id: 用户 ID
    """
    return await list_orders_impl(user_id)


@mcp.tool()
async def update_status(order_id: str, status: str) -> dict[str, Any]:
    """更新订单状态

    Args:
        order_id: 订单号
        status: 新状态（pending/paid/shipped/completed/refunded/cancelled）
    """
    return await update_status_impl(order_id, status)


if __name__ == "__main__":
    mcp.run()
