from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.models import (
    GrowthCard,
    LongTermFact,
    MemorySegment,
    PhaseMemory,
    TurnMemoryEvaluationRecord,
)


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


class StructuredMemoryRepository(ABC):
    """三层记忆系统的结构化仓储接口。"""

    @abstractmethod
    def get_or_create_open_segment(self, *, user_id: str, thread_id: str) -> MemorySegment:
        raise NotImplementedError

    @abstractmethod
    def close_segment(
        self,
        *,
        segment_id: str,
        end_message_id: str | None,
        end_turn_index: int,
        closed_by: str,
    ) -> MemorySegment:
        raise NotImplementedError

    @abstractmethod
    def list_segments(self, *, thread_id: str) -> list[MemorySegment]:
        raise NotImplementedError

    @abstractmethod
    def save_turn_evaluation(self, record: TurnMemoryEvaluationRecord) -> TurnMemoryEvaluationRecord:
        raise NotImplementedError

    @abstractmethod
    def list_turn_evaluations(self, *, thread_id: str) -> list[TurnMemoryEvaluationRecord]:
        raise NotImplementedError

    @abstractmethod
    def save_phase_memory(self, memory: PhaseMemory) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_phase_memories(self, *, segment_id: str) -> list[PhaseMemory]:
        raise NotImplementedError

    @abstractmethod
    def list_phase_memories_for_thread(self, *, thread_id: str) -> list[PhaseMemory]:
        raise NotImplementedError

    @abstractmethod
    def upsert_long_term_fact(self, fact: LongTermFact) -> LongTermFact:
        raise NotImplementedError

    @abstractmethod
    def list_active_long_term_facts(self, *, user_id: str) -> list[LongTermFact]:
        raise NotImplementedError
