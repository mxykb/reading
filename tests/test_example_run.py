from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_example_two_turn_chat_and_memory() -> None:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=False,
    )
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
    assert first_data["mode"] is None
    assert first_data["analysis_object"] is None
    assert first_data["response"]

    archived = client.post(
        f"/threads/{thread_id}/cards/generate",
        json={
            "book_title": "自控力",
            "author": "凯利",
            "mode": None,
        },
    )
    assert archived.status_code == 200
    archive_data = archived.json()
    assert archive_data["mode"] == "excerpt_reflection"
    assert archive_data["analysis_object"]["reason"]
    assert archive_data["analysis_object"]["micro_action"]

    second = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "结合我之前的记录，给我一个今天就能做的建议。",
        },
    )
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["mode"] is None

    memory = client.get(f"/threads/{thread_id}/memory")
    cards = client.get(f"/threads/{thread_id}/cards")
    assert memory.status_code == 200
    assert cards.status_code == 200
    assert len(memory.json()["memory"]) >= 1
    assert len(cards.json()["cards"]) >= 1
