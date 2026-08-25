"""Checkpoint 适配器

本期使用内存实现，后期一键切换 Redis。
提供会话状态的保存、加载、列举、删除能力，供 graph_factory 与 human_in_loop 使用。
"""

from __future__ import annotations

import copy
import time
from typing import Any, Optional, Protocol

from core.exceptions import StateError


class CheckpointBackend(Protocol):
    """Checkpoint 后端协议，内存与 Redis 实现均需满足此接口"""

    def save(self, thread_id: str, state: dict[str, Any]) -> None: ...

    def load(self, thread_id: str, checkpoint_id: Optional[str] = None) -> Optional[dict[str, Any]]: ...

    def list_checkpoints(self, thread_id: str) -> list[dict[str, Any]]: ...

    def delete(self, thread_id: str, checkpoint_id: Optional[str] = None) -> int: ...


class MemoryCheckpointBackend:
    """内存 Checkpoint 实现

    按 thread_id 分组，每个 checkpoint 带自增 id 与时间戳。
    本期单机调试使用，重启即丢失。
    """

    def __init__(self):
        # {thread_id: [{"id": str, "ts": float, "state": dict}, ...]}
        self._store: dict[str, list[dict[str, Any]]] = {}
        self._counter = 0

    def save(self, thread_id: str, state: dict[str, Any]) -> None:
        self._counter += 1
        self._store.setdefault(thread_id, []).append({
            "id": f"ckpt_{self._counter}",
            "ts": time.time(),
            "state": copy.deepcopy(state),  # 深拷贝避免外部修改
        })

    def load(self, thread_id: str, checkpoint_id: Optional[str] = None) -> Optional[dict[str, Any]]:
        ckpts = self._store.get(thread_id, [])
        if not ckpts:
            return None
        if checkpoint_id is None:
            # 默认返回最新
            return copy.deepcopy(ckpts[-1]["state"])
        for c in ckpts:
            if c["id"] == checkpoint_id:
                return copy.deepcopy(c["state"])
        return None

    def list_checkpoints(self, thread_id: str) -> list[dict[str, Any]]:
        return [
            {"id": c["id"], "ts": c["ts"]}
            for c in self._store.get(thread_id, [])
        ]

    def delete(self, thread_id: str, checkpoint_id: Optional[str] = None) -> int:
        if thread_id not in self._store:
            return 0
        if checkpoint_id is None:
            n = len(self._store[thread_id])
            del self._store[thread_id]
            return n
        before = len(self._store[thread_id])
        self._store[thread_id] = [
            c for c in self._store[thread_id] if c["id"] != checkpoint_id
        ]
        return before - len(self._store[thread_id])


class CheckpointAdapter:
    """Checkpoint 适配器

    统一对外接口，通过切换 backend 实现内存→Redis 的无缝迁移。
    """

    def __init__(self, backend: Optional[CheckpointBackend] = None):
        self.backend: CheckpointBackend = backend or MemoryCheckpointBackend()

    def save(self, thread_id: str, state: dict[str, Any]) -> str:
        """保存状态，返回 checkpoint_id"""
        if not thread_id:
            raise StateError("thread_id 不能为空")
        if not isinstance(state, dict):
            raise StateError("state 必须是 dict")
        self.backend.save(thread_id, state)
        ckpts = self.backend.list_checkpoints(thread_id)
        return ckpts[-1]["id"] if ckpts else ""

    def load(self, thread_id: str, checkpoint_id: Optional[str] = None) -> dict[str, Any]:
        """加载状态，不存在则抛 StateError"""
        state = self.backend.load(thread_id, checkpoint_id)
        if state is None:
            raise StateError(f"checkpoint 不存在: thread_id={thread_id}, id={checkpoint_id}")
        return state

    def try_load(self, thread_id: str, checkpoint_id: Optional[str] = None) -> Optional[dict[str, Any]]:
        """加载状态，不存在返回 None（不抛异常）"""
        return self.backend.load(thread_id, checkpoint_id)

    def list_checkpoints(self, thread_id: str) -> list[dict[str, Any]]:
        return self.backend.list_checkpoints(thread_id)

    def delete(self, thread_id: str, checkpoint_id: Optional[str] = None) -> int:
        return self.backend.delete(thread_id, checkpoint_id)

    def use_backend(self, backend: CheckpointBackend) -> None:
        """切换后端（如从内存切到 Redis）"""
        self.backend = backend


# 全局默认适配器（内存）
default_adapter = CheckpointAdapter()
