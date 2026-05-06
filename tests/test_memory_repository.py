from app.domain.models import LongTermFact, MemorySegment, PhaseMemory
from app.memory.inmemory import InMemoryStructuredMemoryRepository
from app.persistence.memory_repository import build_structured_memory_repository


def test_inmemory_memory_repository_creates_and_closes_segment() -> None:
    repo = InMemoryStructuredMemoryRepository()

    segment = repo.get_or_create_open_segment(user_id="u1", thread_id="t1")
    assert isinstance(segment, MemorySegment)
    assert segment.status == "open"

    closed = repo.close_segment(
        segment_id=segment.id,
        end_message_id="m20",
        end_turn_index=20,
        closed_by="manual_archive",
    )

    assert closed.status == "closed"
    assert closed.closed_by == "manual_archive"
    assert closed.end_turn_index == 20


def test_inmemory_memory_repository_stores_phase_memory_and_active_facts() -> None:
    repo = InMemoryStructuredMemoryRepository()
    segment = repo.get_or_create_open_segment(user_id="u1", thread_id="t1")

    repo.save_phase_memory(
        PhaseMemory(
            id="pm1",
            segment_id=segment.id,
            thread_id="t1",
            user_id="u1",
            batch_no=1,
            start_turn_index=1,
            end_turn_index=20,
            summary="阶段总结",
            themes=["主题A"],
            open_questions=["问题A"],
            next_actions=["行动A"],
            source_turn_count=20,
            created_at=segment.created_at,
        )
    )
    repo.upsert_long_term_fact(
        LongTermFact(
            id="lf1",
            user_id="u1",
            fact_type="preference",
            content="用户偏好把讨论落到行动",
            confidence=0.88,
            evidence="多次要求给出下一步",
            source_thread_id="t1",
            source_segment_id=segment.id,
            source_turn_index=6,
            status="active",
            valid_from=segment.created_at,
            valid_to=None,
            updated_at=segment.created_at,
        )
    )

    assert len(repo.list_phase_memories(segment_id=segment.id)) == 1
    assert len(repo.list_active_long_term_facts(user_id="u1")) == 1


def test_build_structured_memory_repository_defaults_to_inmemory() -> None:
    repo = build_structured_memory_repository({"database": {"backend": "memory"}})
    assert repo.__class__.__name__ == "InMemoryStructuredMemoryRepository"


def test_build_structured_memory_repository_uses_mysql_backend() -> None:
    repo = build_structured_memory_repository({"database": {"backend": "mysql", "mysql": {}}})
    assert repo.__class__.__name__ == "MySQLStructuredMemoryRepository"
