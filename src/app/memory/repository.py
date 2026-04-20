from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.models import GrowthCard


class MemoryRepository(ABC):
    """会话记忆仓储接口。"""

    @abstractmethod
    def append_memory(self, thread_id: str, memory_item: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_memories(self, thread_id: str, limit: int | None = None) -> list[str]:
        raise NotImplementedError


class GrowthCardRepository(ABC):
    """成长卡片仓储接口。"""

    @abstractmethod
    def add_card(self, card: GrowthCard) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_cards(self, thread_id: str) -> list[GrowthCard]:
        raise NotImplementedError


class LongTermRepository(ABC):
    """扩展接口：后续可替换成 SQLite/Postgres/向量库等长期沉淀存储。"""

    @abstractmethod
    def save_growth_card(self, card: GrowthCard) -> None:
        raise NotImplementedError
