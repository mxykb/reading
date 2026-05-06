from app.llm.client import MockReadingCoachLLM
from app.memory.inmemory import InMemoryStructuredMemoryRepository
from app.persistence.chat_repository import InMemoryChatRepository
from app.services.memory_job_runner import InlineMemoryJobRunner
from app.services.reading_service import ReadingService


def build_service_with_inline_memory_runner(runner: InlineMemoryJobRunner | None = None) -> ReadingService:
    return ReadingService(
        llm=MockReadingCoachLLM(),
        chat_repository=InMemoryChatRepository(),
        structured_memory_repo=InMemoryStructuredMemoryRepository(),
        memory_job_runner=runner or InlineMemoryJobRunner(),
    )


def test_memory_pipeline_persists_turn_evaluation_and_phase_memory() -> None:
    service = build_service_with_inline_memory_runner()

    for index in range(20):
        service.chat(thread_id="t1", message=f"第{index + 1}轮消息，希望建议更具体", request_id=f"req-{index + 1}")

    evaluation_rows = service.structured_memory_repo.list_turn_evaluations(thread_id="t1")
    phase_rows = service.structured_memory_repo.list_phase_memories_for_thread(thread_id="t1")

    assert len(evaluation_rows) == 20
    assert len(phase_rows) == 1
