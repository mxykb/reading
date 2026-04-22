from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_api_health_and_chat_flow() -> None:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=False,
    )
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    payload = {
        "thread_id": "api-thread-1",
        "message": "摘抄：行动带来改变。",
        "book_title": "刻意练习",
        "author": "Anders Ericsson",
        "mode": None,
    }
    chat_resp = client.post("/chat", json=payload)
    assert chat_resp.status_code == 200
    data = chat_resp.json()
    assert data["thread_id"] == "api-thread-1"
    assert data["analysis_object"] is not None
    assert data["analysis_object"]["reason"]
    assert data["growth_card"] is not None

    memory_resp = client.get("/threads/api-thread-1/memory")
    assert memory_resp.status_code == 200
    assert len(memory_resp.json()["memory"]) >= 1

    cards_resp = client.get("/threads/api-thread-1/cards")
    assert cards_resp.status_code == 200
    assert len(cards_resp.json()["cards"]) >= 1
