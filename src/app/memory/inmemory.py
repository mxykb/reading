from __future__ import annotations

from collections import defaultdict
from threading import RLock

from app.domain.models import GrowthCard
from app.memory.repository import GrowthCardRepository, LongTermRepository, MemoryRepository
from app.utils.logging import get_logger

logger = get_logger(__name__)


class InMemoryMemoryRepository(MemoryRepository):
    """会话记忆的内存实现。"""

    def __init__(self) -> None:
        # _store: thread_id -> memory summary lines
        self._store: dict[str, list[str]] = defaultdict(list)
        # 线程安全锁，避免并发请求时出现读写竞争。
        self._lock = RLock()
        logger.info("初始化会话记忆仓储：%s", type(self).__name__)

    def append_memory(self, thread_id: str, memory_item: str) -> None:
        """向指定 thread 追加一条记忆摘要。"""
        with self._lock:
            self._store[thread_id].append(memory_item)
            count = len(self._store[thread_id])
        logger.info("写入会话记忆：线程：%s 数量：%d", thread_id, count)

    def get_memories(self, thread_id: str, limit: int | None = None) -> list[str]:
        """读取指定 thread 的记忆，支持按最新 N 条截断。"""
        with self._lock:
            items = list(self._store.get(thread_id, []))
        if limit is None:
            logger.info("读取会话记忆：线程：%s 数量：%d 限制：%s", thread_id, len(items), limit)
            return items

        sliced = items[-limit:]
        logger.info("读取会话记忆：线程：%s 数量：%d 限制：%s", thread_id, len(sliced), limit)
        return sliced


class InMemoryGrowthCardRepository(GrowthCardRepository, LongTermRepository):
    """成长卡片仓储的内存实现，同时实现长期沉淀接口。"""

    def __init__(self) -> None:
        # _store: thread_id -> growth cards
        self._store: dict[str, list[GrowthCard]] = defaultdict(list)
        self._lock = RLock()
        logger.info("初始化成长卡片仓储：%s", type(self).__name__)

    def add_card(self, card: GrowthCard) -> None:
        """新增一张成长卡片。"""
        with self._lock:
            self._store[card.thread_id].append(card)
            count = len(self._store[card.thread_id])
        logger.info(
            "写入成长卡片：线程：%s 卡片ID：%s 数量：%d",
            card.thread_id,
            card.id,
            count,
        )

    def list_cards(self, thread_id: str) -> list[GrowthCard]:
        """列出指定 thread 的全部成长卡片。"""
        with self._lock:
            cards = list(self._store.get(thread_id, []))
        logger.info("读取成长卡片：线程：%s 数量：%d", thread_id, len(cards))
        return cards

    def save_growth_card(self, card: GrowthCard) -> None:
        """长期沉淀接口的 InMemory 版本，当前复用 add_card。"""
        logger.info("写入长期沉淀：线程：%s 卡片ID：%s", card.thread_id, card.id)
        self.add_card(card)

