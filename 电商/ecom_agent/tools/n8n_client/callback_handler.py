"""N8n 回调处理器

接收 N8n 工作流执行完成后的回调，唤醒 human_in_loop 暂停的会话。
参考 docs/大纲.md 阶段 2.3 + 4.2。
"""

from __future__ import annotations

import time
from typing import Any, Optional

from core.exceptions import N8nError, StateError
from core.human_in_loop import HumanInLoop, default_hil


class CallbackHandler:
    """N8n 回调处理器

    用法：
        handler = CallbackHandler()
        result = handler.handle({
            "request_id": "req_xxx",
            "intervention_id": "hi_xxx",
            "approved": True,
            "comment": "已核实",
            "data": {...},
        })
    """

    def __init__(self, hil: Optional[HumanInLoop] = None):
        self._hil = hil or default_hil
        # 已处理回调的去重记录 {request_id: ts}
        self._processed: dict[str, float] = {}

    def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        """处理 N8n 回调

        payload 结构：
            - request_id: 请求唯一 ID（用于幂等去重）
            - intervention_id: 人工介入请求 ID
            - approved: 是否通过审批
            - comment: 审批备注
            - data: 工作流返回数据（仅记录，不消费）

        Returns:
            处理结果摘要

        Raises:
            N8nError: payload 非法 / 缺少 intervention_id / 唤醒失败
        """
        if not isinstance(payload, dict):
            raise N8nError("回调 payload 必须是 dict")

        request_id = payload.get("request_id")
        if request_id:
            if request_id in self._processed:
                # 幂等：重复回调直接返回
                return {
                    "ok": True,
                    "duplicated": True,
                    "request_id": request_id,
                    "message": "回调已处理过",
                }
            self._processed[request_id] = time.time()

        intervention_id = payload.get("intervention_id")
        if not intervention_id:
            raise N8nError("回调缺少 intervention_id")

        approved = bool(payload.get("approved", False))
        comment = payload.get("comment") or (
            "N8n 自动审批通过" if approved else "N8n 自动审批拒绝"
        )

        try:
            req = self._hil.resume(
                intervention_id,
                approved=approved,
                comment=comment,
            )
        except StateError as e:
            raise N8nError(
                f"回调唤醒失败: {e}",
                workflow_id=intervention_id,
            ) from e

        return {
            "ok": True,
            "duplicated": False,
            "request_id": request_id,
            "intervention_id": intervention_id,
            "thread_id": req.thread_id,
            "status": req.status,
        }

    def list_processed(self) -> list[str]:
        """已处理的 request_id 列表（按时间顺序）"""
        return sorted(
            self._processed.keys(),
            key=lambda k: self._processed[k],
        )


# 全局默认实例
default_handler = CallbackHandler()
