from app.graph.chat_pipeline_nodes import ChatPipelineNodes
from app.domain.models import LongTermFact, PhaseMemory
from app.llm.client import MockReadingCoachLLM
from app.memory.inmemory import InMemoryStructuredMemoryRepository
from app.persistence.chat_repository import InMemoryChatRepository


def test_working_memory_assembly_orders_facts_then_phase_memories_then_recent_turns() -> None:
    llm = MockReadingCoachLLM()
    repo = InMemoryStructuredMemoryRepository()
    chat_repo = InMemoryChatRepository()
    segment = repo.get_or_create_open_segment(user_id="u1", thread_id="t1")
    repo.upsert_long_term_fact(
        LongTermFact(
            id="fact-1",
            user_id="u1",
            fact_type="preference",
            content="用户希望建议更具体",
            confidence=0.9,
            evidence="多次提到具体",
            source_thread_id="t1",
            source_segment_id=segment.id,
            source_turn_index=1,
            status="active",
            valid_from=segment.created_at,
            valid_to=None,
            updated_at=segment.created_at,
        )
    )
    repo.save_phase_memory(
        PhaseMemory(
            id="phase-1",
            segment_id=segment.id,
            thread_id="t1",
            user_id="u1",
            batch_no=1,
            start_turn_index=1,
            end_turn_index=20,
            summary="阶段总结",
            themes=["行动闭环"],
            open_questions=[],
            next_actions=[],
            source_turn_count=20,
            created_at=segment.created_at,
        )
    )
    chat_repo.upsert_session(session_id="t1", user_id="u1", title="t1", book_title=None, author=None)
    chat_repo.append_message(session_id="t1", user_id="u1", role="user", content="A")
    chat_repo.append_message(session_id="t1", user_id="Mock", role="assistant", content="B")

    nodes = ChatPipelineNodes(llm=llm, structured_memory_repo=repo, chat_repository=chat_repo)
    state = nodes.load_working_memory({"user_id": "u1", "thread_id": "t1", "segment_id": segment.id})

    assert state["working_memory_sections"][0]["label"] == "长期事实背景"
    assert state["working_memory_sections"][1]["label"] == "当前阶段已沉淀记忆"
    assert state["working_memory_sections"][2]["label"] == "当前阶段未沉淀对话"
