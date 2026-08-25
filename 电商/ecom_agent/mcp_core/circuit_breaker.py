"""熔断器：连续失败 N 次后开启，冷却期后半开试探

状态机：closed（正常）→ open（熔断）→ half_open（试探）→ closed/open
"""
from __future__ import annotations

import time


class CircuitBreaker:
    """熔断器"""

    def __init__(self, fail_threshold: int = 5, cooldown_seconds: float = 30.0):
        self.fail_threshold = fail_threshold
        self.cooldown_seconds = cooldown_seconds
        self._fail_count: int = 0
        self._state: str = "closed"  # closed | open | half_open
        self._opened_at: float = 0.0

    @property
    def state(self) -> str:
        return self._state

    def can_call(self) -> bool:
        """是否允许发起调用"""
        if self._state == "closed":
            return True
        if self._state == "open":
            if time.time() - self._opened_at > self.cooldown_seconds:
                self._state = "half_open"
                return True
            return False
        # half_open：允许一次试探
        return True

    def on_success(self) -> None:
        self._fail_count = 0
        self._state = "closed"

    def on_failure(self) -> None:
        self._fail_count += 1
        if self._fail_count >= self.fail_threshold:
            self._state = "open"
            self._opened_at = time.time()
        elif self._state == "half_open":
            # half_open 时一次失败即重新 open
            self._state = "open"
            self._opened_at = time.time()
