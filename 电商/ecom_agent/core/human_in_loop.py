"""Human-in-loop 人工介入

提供会话暂停、唤醒基础逻辑，配合 CheckpointAdapter 实现断点续跑。
典型场景：售后退款审核、风控大额订单复核。
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Optional

from core.checkpoint_adapter import CheckpointAdapter, default_adapter
from core.exceptions import StateError


# 暂停状态枚举
PENDING = "pending"      # 等待人工处理
APPROVED = "approved"    # 已通过
REJECTED = "rejected"    # 已拒绝


class PendingIntervention:
    """一次人工介入请求"""

    def __init__(
        self,
        thread_id: str,
        reason: str,
        *,
        context: Optional[dict[str, Any]] = None,
        intervention_id: Optional[str] = None,
    ):
        self.id = intervention_id or f"hi_{uuid.uuid4().hex[:8]}"
        self.thread_id = thread_id
        self.reason = reason
        self.context = context or {}
        self.status = PENDING
        self.created_at = time.time()
        self.resolved_at: Optional[float] = None
        self.review_comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "reason": self.reason,
            "context": self.context,
            "status": self.status,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "review_comment": self.review_comment,
        }


class HumanInLoop:
    """人工介入管理器

    用法：
        hil = HumanInLoop()
        req = hil.pause(thread_id, "大额退款需审核", context={"order_id": "..."})
        # ... 人工审批 ...
        hil.resume(req.id, approved=True, comment="已核实")
    """

    def __init__(self, checkpoint: Optional[CheckpointAdapter] = None):
        self._checkpoint = checkpoint or default_adapter
        # {intervention_id: PendingIntervention}
        self._pending: dict[str, PendingIntervention] = {}
        # {thread_id: [intervention_id, ...]}
        self._by_thread: dict[str, list[str]] = {}

    def pause(
        self,
        thread_id: str,
        reason: str,
        *,
        context: Optional[dict[str, Any]] = None,
        state: Optional[dict[str, Any]] = None,
    ) -> PendingIntervention:
        """暂停会话，发起人工介入请求

        Args:
            thread_id: 会话 ID
            reason: 暂停原因
            context: 人工审批所需上下文
            state: 若提供，会同时保存为 checkpoint
        """
        if not thread_id:
            raise StateError("thread_id 不能为空")
        if not reason:
            raise StateError("reason 不能为空")

        req = PendingIntervention(thread_id, reason, context=context)
        self._pending[req.id] = req
        self._by_thread.setdefault(thread_id, []).append(req.id)

        if state is not None:
            state = dict(state)
            state["handoff_to_human"] = True
            state["handoff_reason"] = reason
            self._checkpoint.save(thread_id, state)

        return req

    def resume(
        self,
        intervention_id: str,
        *,
        approved: bool,
        comment: str = "",
    ) -> PendingIntervention:
        """唤醒已暂停的会话

        Args:
            intervention_id: 介入请求 ID
            approved: 是否通过
            comment: 审批备注
        """
        req = self._pending.get(intervention_id)
        if req is None:
            raise StateError(f"人工介入请求不存在: {intervention_id}")
        if req.status != PENDING:
            raise StateError(f"请求已处理，当前状态: {req.status}")

        req.status = APPROVED if approved else REJECTED
        req.resolved_at = time.time()
        req.review_comment = comment
        return req

    def get(self, intervention_id: str) -> Optional[PendingIntervention]:
        return self._pending.get(intervention_id)

    def find_by_context(self, key: str, value: Any) -> Optional[PendingIntervention]:
        """按 context 字段查找介入请求（如 feishu_instance_code）

        用于审批事件回流：飞书审批事件只带 instance_code，
        需要用它反查对应的 intervention。
        """
        for req in self._pending.values():
            if req.context.get(key) == value:
                return req
        return None

    def list_pending(self, thread_id: Optional[str] = None) -> list[PendingIntervention]:
        """列出待处理请求，可按 thread_id 过滤"""
        result = []
        for req in self._pending.values():
            if req.status != PENDING:
                continue
            if thread_id and req.thread_id != thread_id:
                continue
            result.append(req)
        return result

    def list_by_thread(self, thread_id: str) -> list[PendingIntervention]:
        """列出某会话所有介入记录"""
        ids = self._by_thread.get(thread_id, [])
        return [self._pending[i] for i in ids if i in self._pending]

    def cancel(self, intervention_id: str) -> bool:
        """取消未处理的请求"""
        req = self._pending.get(intervention_id)
        if req is None or req.status != PENDING:
            return False
        req.status = REJECTED
        req.resolved_at = time.time()
        req.review_comment = "已取消"
        return True


# 全局默认实例
default_hil = HumanInLoop()
