"""请求重试工具

提供 async 重试装饰器，支持指数退避与异常过滤。
参考 docs/大纲.md 阶段 2.4a。
"""

from __future__ import annotations

import asyncio
import functools
from typing import Any, Awaitable, Callable, Iterable, Optional, Tuple, Type

# 默认触发重试的异常类型
DEFAULT_RETRY_EXCEPTIONS: Tuple[Type[BaseException], ...] = (Exception,)


def async_retry(
    max_retries: int = 2,
    base_delay: float = 0.5,
    *,
    exceptions: Iterable[Type[BaseException]] = DEFAULT_RETRY_EXCEPTIONS,
    retry_on: Optional[Callable[[BaseException], bool]] = None,
) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """异步重试装饰器

    Args:
        max_retries: 最大重试次数（不含首次执行）
        base_delay: 基础延迟（秒），按 2^attempt 指数退避
        exceptions: 触发重试的异常类型
        retry_on: 自定义判断函数，返回 True 才重试（与 exceptions 取交集）

    Returns:
        装饰后的异步函数

    用法：
        @async_retry(max_retries=3, base_delay=0.1)
        async def fetch(): ...
    """
    if max_retries < 0:
        raise ValueError("max_retries 不能为负")
    if base_delay < 0:
        raise ValueError("base_delay 不能为负")

    ex_tuple = tuple(exceptions)

    def decorator(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_error: Optional[BaseException] = None
            for attempt in range(max_retries + 1):
                try:
                    return await fn(*args, **kwargs)
                except ex_tuple as e:
                    last_error = e
                    # 自定义过滤：不满足条件则直接抛出
                    if retry_on is not None and not retry_on(e):
                        raise
                    if attempt < max_retries:
                        await asyncio.sleep(base_delay * (2 ** attempt))
                    continue
            assert last_error is not None
            raise last_error

        return wrapper

    return decorator
