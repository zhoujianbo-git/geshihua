"""CircuitBreaker 熔断器测试"""
import time
from unittest.mock import patch

from mcp_core.circuit_breaker import CircuitBreaker


def test_initial_state_is_closed():
    cb = CircuitBreaker()
    assert cb.state == "closed"
    assert cb.can_call() is True


def test_opens_after_fail_threshold():
    cb = CircuitBreaker(fail_threshold=3, cooldown_seconds=60)
    cb.on_failure()
    cb.on_failure()
    assert cb.state == "closed"  # 还没到阈值
    cb.on_failure()
    assert cb.state == "open"
    assert cb.can_call() is False


def test_open_blocks_calls_within_cooldown():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=60)
    cb.on_failure()
    assert cb.state == "open"
    assert cb.can_call() is False


def test_open_transitions_to_half_open_after_cooldown():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    assert cb.state == "open"
    time.sleep(0.02)
    assert cb.can_call() is True
    assert cb.state == "half_open"


def test_half_open_success_closes():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    time.sleep(0.02)
    cb.can_call()  # 触发转 half_open
    cb.on_success()
    assert cb.state == "closed"
    assert cb.can_call() is True


def test_half_open_failure_reopens():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    time.sleep(0.02)
    cb.can_call()  # half_open
    cb.on_failure()
    assert cb.state == "open"


def test_success_resets_fail_count():
    cb = CircuitBreaker(fail_threshold=3)
    cb.on_failure()
    cb.on_failure()
    cb.on_success()
    # 失败计数被重置
    cb.on_failure()
    cb.on_failure()
    assert cb.state == "closed"  # 只 2 次，未达阈值 3
