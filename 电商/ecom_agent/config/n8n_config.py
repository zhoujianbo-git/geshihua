"""N8n 配置"""
from __future__ import annotations

from config.settings import settings


class N8nConfig:
    """N8n 连接配置"""

    def __init__(self):
        self.host = settings.N8N_HOST
        self.callback_url = settings.N8N_CALLBACK
        self.webhook_base = f"{self.host.rstrip('/')}/webhook"

    def webhook_url(self, workflow_id: str) -> str:
        """构造工作流 webhook 触发 URL"""
        return f"{self.webhook_base}/{workflow_id.lstrip('/')}"


n8n_config = N8nConfig()
