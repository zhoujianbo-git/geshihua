"""工具结果缓存（TTL + LRU 淘汰）

对幂等读工具启用缓存，写工具调用后失效相关缓存。
"""
from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Optional


def make_key(tool_name: str, params: dict) -> str:
    """生成缓存 key

    用 frozenset(sorted(params.items())) 保证参数顺序无关。
    """
    try:
        param_hash = hash(frozenset(sorted(params.items())))
    except TypeError:
        # 不可哈希的值退化为 repr
        param_hash = hash(repr(sorted(params.items(), key=lambda x: str(x))))
    return f"{tool_name}:{param_hash}"


class ToolCache:
    """简易 TTL + LRU 缓存"""

    def __init__(self, ttl: float, max_entries: int):
        self.ttl = ttl
        self.max_entries = max_entries
        self._store: OrderedDict[str, tuple[Any, float]] = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expire_at = entry
        if time.time() > expire_at:
            # 已过期
            del self._store[key]
            return None
        # LRU：移到末尾
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (value, time.time() + self.ttl)
        self._store.move_to_end(key)
        # 淘汰
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def invalidate(self, pattern: str = "*") -> None:
        """失效缓存

        pattern="*" 清空全部；
        pattern="order.*" 清空 order server 所有缓存。
        """
        if pattern == "*":
            self._store.clear()
            return
        if pattern.endswith(".*"):
            prefix = pattern[:-2] + "."
            keys_to_del = [k for k in self._store if k.startswith(prefix)]
            for k in keys_to_del:
                del self._store[k]
