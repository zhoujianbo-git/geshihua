"""N8n Webhook 客户端

通过 Webhook 触发 N8n 工作流，本期仅保留触发工作流与回调两个核心方法。
参考 docs/大纲.md 阶段 2.3。
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

import httpx

from config.log_config import get_logger
from config.settings import settings
from core.exceptions import N8nError

logger = get_logger("n8n.webhook")


class WebhookClient:
    """N8n Webhook 触发客户端

    用法：
        client = WebhookClient()
        result = await client.trigger_workflow(
            "after-sale-ticket",
            {"order_id": "ORD20240001"},
            thread_id="sess_xxx",
        )
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        *,
        callback_url: Optional[str] = None,
        timeout: float = 30.0,
        client: Optional[httpx.AsyncClient] = None,
    ):
        self.base_url = (base_url or settings.N8N_HOST).rstrip("/")
        self.callback_url = callback_url or settings.N8N_CALLBACK
        self.timeout = timeout
        # 支持注入 client 便于测试（与 OpenAICompatibleLLM 一致）
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def trigger_workflow(
        self,
        workflow_id: str,
        payload: Optional[dict[str, Any]] = None,
        *,
        thread_id: Optional[str] = None,
        wait_for_response: bool = False,
    ) -> dict[str, Any]:
        """触发 N8n 工作流

        Args:
            workflow_id: N8n 中工作流的 webhook 路径标识
            payload: 传给工作流的输入数据
            thread_id: 关联会话 ID，便于回调定位
            wait_for_response: True=阻塞等待整条工作流跑完（旧行为）；
                False（默认）= fire-and-forget：n8n 收到 webhook 即开始执行，
                客户端不等工作流完成，结果由 n8n 回调 /api/n8n/callback 异步送达。

        Returns:
            工作流响应 JSON；fire-and-forget 模式下若 n8n 未在短时间内响应，
            返回 {"status": "accepted", ...} 表示已触发、结果走回调。

        Raises:
            N8nError: workflow_id 为空 / 连接失败 / HTTP 非 2xx / 响应解析失败
        """
        if not workflow_id:
            raise N8nError("workflow_id 不能为空", workflow_id="")

        url = f"{self.base_url}/webhook/{workflow_id.lstrip('/')}"
        body = dict(payload or {})
        # 注入回调相关信息（不覆盖业务传入）
        body.setdefault("callback_url", self.callback_url)
        body.setdefault("request_id", f"req_{uuid.uuid4().hex[:12]}")
        if thread_id:
            body.setdefault("thread_id", thread_id)

        # fire-and-forget：connect 给足（连不上 n8n 要报错），read 短
        # （n8n 已连接并收到 webhook 后工作流异步执行，read 超时视为已触发）。
        # 这样对话链路立即返回安抚语，不被 n8n 工作流阻塞——
        # 曾因 POST 等整条工作流跑完（~17s）导致安抚语与卡片同时/晚于卡片到达用户。
        timeout = (
            None if wait_for_response
            else httpx.Timeout(connect=5.0, read=3.0, write=5.0, pool=5.0)
        )

        try:
            resp = await self._client.post(url, json=body, timeout=timeout)
        except httpx.ReadTimeout:
            # n8n 已收到 webhook、工作流异步执行中，结果走回调
            logger.info(
                "n8n_workflow_triggered_async workflow_id=%s thread_id=%s",
                workflow_id, thread_id or body.get("thread_id"),
            )
            return {
                "status": "accepted",
                "workflow_id": workflow_id,
                "thread_id": thread_id or body.get("thread_id"),
            }
        except httpx.TimeoutException as e:
            # connect/write/pool 超时 = 真正的触发失败（n8n 不可达或请求发不出）
            raise N8nError(
                f"N8n webhook 触发超时: {e}",
                workflow_id=workflow_id,
            ) from e
        except httpx.RequestError as e:
            raise N8nError(
                f"N8n webhook 触发网络错误: {e}",
                workflow_id=workflow_id,
            ) from e

        if resp.status_code >= 400:
            raise N8nError(
                f"N8n webhook 触发失败: HTTP {resp.status_code}, {resp.text[:200]}",
                workflow_id=workflow_id,
            )

        try:
            # N8n webhook 可能返回空 body（200 + 无 content），容忍这种情况
            text = resp.text.strip()
            if not text:
                data = {"status": "ok", "http_status": resp.status_code}
            else:
                data = resp.json()
        except ValueError as e:
            raise N8nError(
                f"N8n webhook 响应解析失败: {e}",
                workflow_id=workflow_id,
            ) from e

        # 注意：不在此处做兜底回调。
        # N8n 工作流自身的 HTTP Request 节点负责回调 /api/n8n/callback。
        # 早期兜底逻辑（await/_trigger_callback）会触发 anyio cancel scope 冲突，
        # 导致 MCP 子进程调用栈出错 + server.py shutdown，已移除。

        return data

    async def close(self) -> None:
        await self._client.aclose()
