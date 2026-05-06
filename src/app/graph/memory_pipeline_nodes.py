from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.domain.models import LongTermFact, PhaseMemory, TurnMemoryEvaluationRecord
from app.graph.memory_pipeline_state import MemoryPipelineState
from app.llm.client import ReadingCoachLLM
from app.memory.repository import StructuredMemoryRepository
from app.persistence.chat_repository import ChatRepository


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MemoryPipelineNodes:
    """异步记忆沉淀链路的节点集合。"""

    def __init__(
        self,
        *,
        llm: ReadingCoachLLM,
        structured_memory_repo: StructuredMemoryRepository,
        chat_repository: ChatRepository,
    ) -> None:
        self.llm = llm
        self.structured_memory_repo = structured_memory_repo
        self.chat_repository = chat_repository

    def evaluate_turn_memory(self, state: MemoryPipelineState) -> MemoryPipelineState:
        recent_messages = self.chat_repository.list_recent_messages(session_id=state["thread_id"], limit=8)
        long_term_facts = self.structured_memory_repo.list_active_long_term_facts(user_id=state["user_id"])
        state["evaluation_result"] = self.llm.evaluate_turn_memory(
            user_input=state["user_input"],
            assistant_response=state["assistant_response"],
            segment_context=[f"{item.role}: {item.content}" for item in recent_messages],
            long_term_facts=[item.content for item in long_term_facts],
        )
        return state

    def persist_turn_evaluation(self, state: MemoryPipelineState) -> MemoryPipelineState:
        evaluation = state["evaluation_result"]
        record = TurnMemoryEvaluationRecord(
            id=uuid4().hex,
            user_id=state["user_id"],
            thread_id=state["thread_id"],
            segment_id=state["segment_id"],
            turn_index=state["turn_index"],
            user_message_id=state["user_message_id"],
            assistant_message_id=state["assistant_message_id"],
            conversation_quality_score=evaluation.conversation_quality_score,
            quality_reason=evaluation.quality_reason,
            is_phase_memory_worthy=evaluation.is_phase_memory_worthy,
            phase_memory_reason=evaluation.phase_memory_reason,
            long_term_fact_signal=evaluation.long_term_fact_signal,
            created_at=utcnow(),
        )
        state["evaluation_record"] = self.structured_memory_repo.save_turn_evaluation(record)
        return state

    def upsert_long_term_facts(self, state: MemoryPipelineState) -> MemoryPipelineState:
        evaluation = state["evaluation_result"]
        created_at = utcnow()
        facts: list[LongTermFact] = []
        if not evaluation.long_term_fact_signal:
            state["pending_long_term_facts"] = facts
            return state

        for candidate in evaluation.long_term_facts:
            fact = LongTermFact(
                id=uuid4().hex,
                user_id=state["user_id"],
                fact_type=candidate.fact_type,
                content=candidate.content,
                confidence=candidate.confidence,
                evidence=candidate.evidence,
                source_thread_id=state["thread_id"],
                source_segment_id=state["segment_id"],
                source_turn_index=state["turn_index"],
                status="active",
                valid_from=created_at,
                valid_to=None,
                updated_at=created_at,
            )
            facts.append(self.structured_memory_repo.upsert_long_term_fact(fact))
        state["pending_long_term_facts"] = facts
        return state

    def check_phase_window_ready(self, state: MemoryPipelineState) -> MemoryPipelineState:
        segments = self.structured_memory_repo.list_segments(thread_id=state["thread_id"])
        segment = next((item for item in segments if item.id == state["segment_id"]), None)
        if segment is None:
            state["phase_memory_ready"] = False
            return state

        phase_memories = self.structured_memory_repo.list_phase_memories(segment_id=state["segment_id"])
        next_start = (
            max((item.end_turn_index for item in phase_memories), default=segment.start_turn_index - 1) + 1
        )
        turn_count = state["turn_index"] - next_start + 1
        if turn_count < 20:
            state["phase_memory_ready"] = False
            return state

        state["phase_memory_ready"] = True
        state["phase_memory_start_turn_index"] = next_start
        state["phase_memory_end_turn_index"] = next_start + 19
        return state

    def generate_phase_memory(self, state: MemoryPipelineState) -> MemoryPipelineState:
        if not state.get("phase_memory_ready"):
            return state

        turns = self.chat_repository.list_session_turns(session_id=state["thread_id"])
        selected_turns = [
            turn
            for turn in turns
            if state["phase_memory_start_turn_index"] <= turn.turn_index <= state["phase_memory_end_turn_index"]
        ]
        payload = self.llm.summarize_phase_memory(
            turns=[
                f"user: {turn.user_message.content}\nassistant: {turn.assistant_message.content if turn.assistant_message else ''}".rstrip()
                for turn in selected_turns
            ]
        )
        existing = self.structured_memory_repo.list_phase_memories(segment_id=state["segment_id"])
        state["pending_phase_memory"] = PhaseMemory(
            id=uuid4().hex,
            segment_id=state["segment_id"],
            thread_id=state["thread_id"],
            user_id=state["user_id"],
            batch_no=len(existing) + 1,
            start_turn_index=state["phase_memory_start_turn_index"],
            end_turn_index=state["phase_memory_end_turn_index"],
            summary=payload.summary,
            themes=payload.themes,
            open_questions=payload.open_questions,
            next_actions=payload.next_actions,
            source_turn_count=payload.source_turn_count,
            created_at=utcnow(),
        )
        return state

    def persist_phase_memory(self, state: MemoryPipelineState) -> MemoryPipelineState:
        phase_memory = state.get("pending_phase_memory")
        if phase_memory is not None:
            self.structured_memory_repo.save_phase_memory(phase_memory)
        return state
