from app.domain.enums import ReadingMode
from app.llm.client import MockReadingCoachLLM
from app.memory.inmemory import InMemoryGrowthCardRepository, InMemoryMemoryRepository
from app.services.reading_service import ReadingService


def test_excerpt_flow_creates_card_and_memory() -> None:
    memory_repo = InMemoryMemoryRepository()
    card_repo = InMemoryGrowthCardRepository()
    service = ReadingService(
        llm=MockReadingCoachLLM(),
        memory_repo=memory_repo,
        card_repo=card_repo,
        long_term_repo=card_repo,
    )

    chat_result = service.chat(
        thread_id="thread-excerpt",
        message="摘抄：真正的自由来自自律。",
        book_title="自控力",
        author="凯利",
    )
    assert chat_result.growth_card is None

    result = service.generate_growth_card(
        thread_id="thread-excerpt",
        book_title="自控力",
        author="凯利",
    )
    assert result.mode == ReadingMode.excerpt_reflection
    assert result.analysis_object is not None
    assert result.analysis_object.reason
    assert result.growth_card is not None
    assert "一个微行动" in result.response

    cards = service.get_thread_cards("thread-excerpt")
    assert len(cards) == 1

    memory = service.get_thread_memory("thread-excerpt")
    assert len(memory) == 1
