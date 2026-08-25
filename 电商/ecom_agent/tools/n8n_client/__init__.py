"""N8n 客户端：Webhook 触发 + 回调接收

只保留两个核心方法（参考 docs/大纲.md 阶段 2.3）：
- WebhookClient.trigger_workflow: 触发 N8n 工作流
- CallbackHandler.handle: 接收 N8n 回调并唤醒会话
"""

from .webhook_client import WebhookClient
from .callback_handler import CallbackHandler, default_handler

__all__ = ["WebhookClient", "CallbackHandler", "default_handler"]
