"""N8n 工具 MCP server

封装 WebhookClient，通过 MCP 协议暴露 1 个工具：
    - trigger_workflow(workflow_id, payload?, thread_id?) -> dict

启动：
    python -m mcp_core.servers.n8n_server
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


from tools.n8n_client.webhook_client import WebhookClient

mcp = FastMCP("n8n")

# 模块级 client 实例（可被 set_webhook_client 替换，便于测试注入）
_webhook_client: Optional[WebhookClient] = None


def _get_client() -> WebhookClient:
    global _webhook_client
    if _webhook_client is None:
        _webhook_client = WebhookClient()
    return _webhook_client


def set_webhook_client(client: Optional[WebhookClient]) -> None:
    """注入自定义 client（测试用）；传 None 重置为默认"""
    global _webhook_client
    _webhook_client = client


async def trigger_workflow_impl(
    workflow_id: str,
    payload: Optional[dict[str, Any]] = None,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    """触发 N8n 工作流"""
    return await _get_client().trigger_workflow(workflow_id, payload, thread_id=thread_id)


@mcp.tool()
async def trigger_workflow(
    workflow_id: str,
    payload: Optional[dict[str, Any]] = None,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    """触发 N8n 工作流

    Args:
        workflow_id: N8n 工作流 webhook 路径标识
        payload: 传给工作流的输入数据
        thread_id: 关联会话 ID（回调定位用）
    """
    return await trigger_workflow_impl(workflow_id, payload, thread_id)


if __name__ == "__main__":
    mcp.run()
