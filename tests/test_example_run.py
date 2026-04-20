from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_example_two_turn_chat_and_memory() -> None:
    app = create_app(service=ReadingService(llm=MockReadingCoachLLM()))
    client = TestClient(app)
    thread_id = "example-thread"

    first = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "摘抄：真正的自由来自自律。",
            "book_title": "自控力",
            "author": "凯利",
        },
    )
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["mode"] == "excerpt_reflection"
    assert "一个微行动" in first_data["response"]

    second = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "结合我之前的记录，给我一个今天就能做的建议。",
        },
    )
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["mode"] == "history_qa"
    assert "基于历史记忆回答" in second_data["analysis_object"]["summary"]

    memory = client.get(f"/threads/{thread_id}/memory")
    cards = client.get(f"/threads/{thread_id}/cards")
    assert memory.status_code == 200
    assert cards.status_code == 200
    assert len(memory.json()["memory"]) >= 2
    assert len(cards.json()["cards"]) >= 2
