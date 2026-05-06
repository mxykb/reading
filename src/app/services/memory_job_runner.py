from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from app.utils.logging import get_logger

logger = get_logger(__name__)


class MemoryJobRunner(Protocol):
    """提交异步记忆沉淀任务的执行器协议。"""

    def submit(self, fn: Callable[[], None]) -> None:
        ...


class ThreadPoolMemoryJobRunner:
    """生产默认实现，使用轻量线程池做 best-effort 后台沉淀。"""

    def __init__(self, max_workers: int = 2) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max(1, int(max_workers or 1)),
            thread_name_prefix="memory-pipeline",
        )

    def submit(self, fn: Callable[[], None]) -> None:
        future = self._executor.submit(fn)

        def _log_failure(done_future) -> None:
            exc = done_future.exception()
            if exc:
                logger.exception("异步记忆任务执行失败：%s", exc)

        future.add_done_callback(_log_failure)


class InlineMemoryJobRunner:
    """测试实现，提交即同步执行，便于断言异步结果。"""

    def submit(self, fn: Callable[[], None]) -> None:
        fn()
