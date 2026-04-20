from __future__ import annotations

from collections import defaultdict
from threading import RLock

from app.domain.models import GrowthCard
from app.memory.repository import GrowthCardRepository, LongTermRepository, MemoryRepository


class InMemoryMemoryRepository(MemoryRepository):
    """会话记忆的内存实现。"""

    def __init__(self) -> None:
        # _store: thread_id -> memory summary lines
        self._store: dict[str, list[str]] = defaultdict(list)
        # 线程安全锁，避免并发请求时出现读写竞争。
        self._lock = RLock()

    def append_memory(self, thread_id: str, memory_item: str) -> None:
        """向指定 thread 追加一条记忆摘要。"""
        with self._lock:
            self._store[thread_id].append(memory_item)

    def get_memories(self, thread_id: str, limit: int | None = None) -> list[str]:
        """读取指定 thread 的记忆，支持按最新 N 条截断。"""
        with self._lock:
            items = list(self._store.get(thread_id, []))
        if limit is None:
            return items
        return items[-limit:]


class InMemoryGrowthCardRepository(GrowthCardRepository, LongTermRepository):
    """成长卡片仓储的内存实现，同时实现长期沉淀接口。"""

    def __init__(self) -> None:
        # _store: thread_id -> growth cards
        self._store: dict[str, list[GrowthCard]] = defaultdict(list)
        self._lock = RLock()

    def add_card(self, card: GrowthCard) -> None:
        """新增一张成长卡片。"""
        with self._lock:
            self._store[card.thread_id].append(card)

    def list_cards(self, thread_id: str) -> list[GrowthCard]:
        """列出指定 thread 的全部成长卡片。"""
        with self._lock:
            return list(self._store.get(thread_id, []))

    def save_growth_card(self, card: GrowthCard) -> None:
        """长期沉淀接口的 InMemory 版本，当前复用 add_card。"""
        self.add_card(card)
