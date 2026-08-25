"""内存会话管理器

本期使用内存 dict 存储 session_id -> EcomState，不接 Redis（预留扩展）。
"""
from __future__ import annotations

import uuid
from typing import Optional

from core.state_schema import EcomState, default_state


class SessionManager:
    """内存会话管理器

    用 dict[session_id, EcomState] 存储，进程重启即丢失。
    后续可替换为 Redis 实现（保持接口不变）。
    """

    def __init__(self) -> None:
        self._sessions: dict[str, EcomState] = {}

    def create_session(self, user_id: str = "U_API") -> str:
        """创建新会话，生成 session_id 并存入表，返回 session_id

        Args:
            user_id: 用户标识，默认 U_API（接口未传时）

        Returns:
            session_id（uuid4 前 8 位）
        """
        session_id = uuid.uuid4().hex[:8]
        self._sessions[session_id] = default_state(user_id=user_id, session_id=session_id)
        return session_id

    def get_session(self, session_id: str) -> Optional[EcomState]:
        """取会话状态，不存在返回 None"""
        return self._sessions.get(session_id)

    def update_session(self, session_id: str, state: EcomState) -> None:
        """更新会话状态"""
        self._sessions[session_id] = state

    def delete_session(self, session_id: str) -> bool:
        """删除会话，返回是否删除成功"""
        return self._sessions.pop(session_id, None) is not None

    def list_sessions(self) -> list[str]:
        """列出所有 session_id（调试用）"""
        return list(self._sessions.keys())


# 模块级单例
session_mgr = SessionManager()
