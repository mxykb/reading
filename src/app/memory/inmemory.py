from __future__ import annotations

from collections import defaultdict
from threading import RLock

from app.domain.models import GrowthCard
from app.memory.repository import GrowthCardRepository, LongTermRepository, MemoryRepository


class InMemoryMemoryRepository(MemoryRepository):
    def __init__(self) -> None:
        self._store: dict[str, list[str]] = defaultdict(list)
        self._lock = RLock()

    def append_memory(self, thread_id: str, memory_item: str) -> None:
        with self._lock:
            self._store[thread_id].append(memory_item)

    def get_memories(self, thread_id: str, limit: int | None = None) -> list[str]:
        with self._lock:
            items = list(self._store.get(thread_id, []))
        if limit is None:
            return items
        return items[-limit:]


class InMemoryGrowthCardRepository(GrowthCardRepository, LongTermRepository):
    def __init__(self) -> None:
        self._store: dict[str, list[GrowthCard]] = defaultdict(list)
        self._lock = RLock()

    def add_card(self, card: GrowthCard) -> None:
        with self._lock:
            self._store[card.thread_id].append(card)

    def list_cards(self, thread_id: str) -> list[GrowthCard]:
        with self._lock:
            return list(self._store.get(thread_id, []))

    def save_growth_card(self, card: GrowthCard) -> None:
        self.add_card(card)
