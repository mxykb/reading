from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

from app.domain.models import (
    GrowthCard,
    LongTermFact,
    MemorySegment,
    PhaseMemory,
    TurnMemoryEvaluationRecord,
)
from app.memory.repository import (
    GrowthCardRepository,
    LongTermRepository,
    MemoryRepository,
    StructuredMemoryRepository,
)
from app.utils.logging import get_logger

logger = get_logger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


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


class InMemoryStructuredMemoryRepository(StructuredMemoryRepository):
    """结构化三层记忆的内存实现。"""

    def __init__(self) -> None:
        self._segments_by_thread: dict[str, list[MemorySegment]] = defaultdict(list)
        self._segments_by_id: dict[str, MemorySegment] = {}
        self._turn_evaluations_by_thread: dict[str, list[TurnMemoryEvaluationRecord]] = defaultdict(list)
        self._phase_memories_by_segment: dict[str, list[PhaseMemory]] = defaultdict(list)
        self._facts_by_user: dict[str, list[LongTermFact]] = defaultdict(list)
        self._lock = RLock()
        logger.info("初始化结构化记忆仓储：%s", type(self).__name__)

    def get_or_create_open_segment(self, *, user_id: str, thread_id: str) -> MemorySegment:
        with self._lock:
            existing = self._segments_by_thread.get(thread_id, [])
            for segment in reversed(existing):
                if segment.status == "open":
                    return segment

            previous = existing[-1] if existing else None
            segment = MemorySegment(
                id=uuid4().hex,
                user_id=user_id,
                thread_id=thread_id,
                segment_index=len(existing) + 1,
                start_turn_index=(previous.end_turn_index or 0) + 1 if previous else 1,
                created_at=utcnow(),
            )
            self._segments_by_thread[thread_id].append(segment)
            self._segments_by_id[segment.id] = segment
            return segment

    def close_segment(
        self,
        *,
        segment_id: str,
        end_message_id: str | None,
        end_turn_index: int,
        closed_by: str,
    ) -> MemorySegment:
        with self._lock:
            segment = self._segments_by_id[segment_id]
            updated = segment.model_copy(
                update={
                    "end_message_id": end_message_id,
                    "end_turn_index": end_turn_index,
                    "status": "closed",
                    "closed_by": closed_by,
                    "closed_at": utcnow(),
                }
            )
            self._segments_by_id[segment_id] = updated
            rows = self._segments_by_thread[segment.thread_id]
            for index, item in enumerate(rows):
                if item.id == segment_id:
                    rows[index] = updated
                    break
            return updated

    def list_segments(self, *, thread_id: str) -> list[MemorySegment]:
        with self._lock:
            return list(self._segments_by_thread.get(thread_id, []))

    def save_turn_evaluation(self, record: TurnMemoryEvaluationRecord) -> TurnMemoryEvaluationRecord:
        with self._lock:
            rows = self._turn_evaluations_by_thread[record.thread_id]
            for index, item in enumerate(rows):
                if item.assistant_message_id == record.assistant_message_id:
                    rows[index] = record
                    return record
            rows.append(record)
            rows.sort(key=lambda item: item.turn_index)
        return record

    def list_turn_evaluations(self, *, thread_id: str) -> list[TurnMemoryEvaluationRecord]:
        with self._lock:
            return list(self._turn_evaluations_by_thread.get(thread_id, []))

    def save_phase_memory(self, memory: PhaseMemory) -> None:
        with self._lock:
            rows = self._phase_memories_by_segment[memory.segment_id]
            for index, item in enumerate(rows):
                if item.id == memory.id or item.batch_no == memory.batch_no:
                    rows[index] = memory
                    break
            else:
                rows.append(memory)
            rows.sort(key=lambda item: item.batch_no)

    def list_phase_memories(self, *, segment_id: str) -> list[PhaseMemory]:
        with self._lock:
            return list(self._phase_memories_by_segment.get(segment_id, []))

    def list_phase_memories_for_thread(self, *, thread_id: str) -> list[PhaseMemory]:
        with self._lock:
            segment_ids = [segment.id for segment in self._segments_by_thread.get(thread_id, [])]
            rows: list[PhaseMemory] = []
            for segment_id in segment_ids:
                rows.extend(self._phase_memories_by_segment.get(segment_id, []))
        return sorted(rows, key=lambda item: (item.start_turn_index, item.batch_no))

    def upsert_long_term_fact(self, fact: LongTermFact) -> LongTermFact:
        with self._lock:
            rows = self._facts_by_user[fact.user_id]
            replaced = False
            for index, item in enumerate(rows):
                if item.status == "active" and item.fact_type == fact.fact_type and item.content == fact.content:
                    rows[index] = fact
                    replaced = True
                    break
            if not replaced:
                updated_rows: list[LongTermFact] = []
                for item in rows:
                    if item.status == "active" and item.fact_type == fact.fact_type and item.content != fact.content:
                        updated_rows.append(
                            item.model_copy(update={"status": "superseded", "valid_to": fact.valid_from, "updated_at": fact.updated_at})
                        )
                    else:
                        updated_rows.append(item)
                updated_rows.append(fact)
                self._facts_by_user[fact.user_id] = updated_rows
                return fact
        return fact

    def list_active_long_term_facts(self, *, user_id: str) -> list[LongTermFact]:
        with self._lock:
            rows = [item for item in self._facts_by_user.get(user_id, []) if item.status == "active"]
        return sorted(rows, key=lambda item: item.updated_at, reverse=True)

