from __future__ import annotations

from typing import TypedDict

from app.domain.models import (
    LongTermFact,
    PhaseMemory,
    TurnMemoryEvaluationRecord,
    TurnMemoryEvaluationResult,
)


class MemoryPipelineState(TypedDict, total=False):
    user_id: str
    thread_id: str
    segment_id: str
    turn_index: int
    user_message_id: str
    assistant_message_id: str
    user_input: str
    assistant_response: str
    evaluation_result: TurnMemoryEvaluationResult
    evaluation_record: TurnMemoryEvaluationRecord
    pending_long_term_facts: list[LongTermFact]
    phase_memory_ready: bool
    phase_memory_start_turn_index: int
    phase_memory_end_turn_index: int
    pending_phase_memory: PhaseMemory
