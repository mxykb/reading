from app.domain.enums import ReadingMode
from app.llm.client import MockReadingCoachLLM
from app.memory.inmemory import InMemoryGrowthCardRepository, InMemoryMemoryRepository
from app.services.reading_service import ReadingService


def test_history_qa_reads_previous_memory() -> None:
    memory_repo = InMemoryMemoryRepository()
    card_repo = InMemoryGrowthCardRepository()
    service = ReadingService(
        llm=MockReadingCoachLLM(),
        memory_repo=memory_repo,
        card_repo=card_repo,
        long_term_repo=card_repo,
    )

    service.chat(
        thread_id="thread-history",
        message="摘抄：专注不是一次只做一件事，而是持续回到重要的事。",
        book_title="深度工作",
        author="Cal Newport",
    )
    service.generate_growth_card(
        thread_id="thread-history",
        book_title="深度工作",
        author="Cal Newport",
    )

    result = service.chat(
        thread_id="thread-history",
        message="结合我之前的阅读记录，给我今天的行动建议。",
    )

    assert result.mode is None
    assert result.analysis_object is None
    # 历史问答回复应显式提到它读取了之前沉淀下来的工作记忆。
    assert "工作记忆" in result.response
    assert "参考" in result.response

    memory = service.get_thread_memory("thread-history")
    assert len(memory) >= 1
