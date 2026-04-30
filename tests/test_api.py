from pathlib import Path

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.document_storage import DocumentStorage
from app.services.reading_service import ReadingService


def test_api_health_and_chat_flow(tmp_path: Path) -> None:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        document_storage=DocumentStorage({"storage": {"backend": "local", "local_dir": str(tmp_path)}}),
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
    assert data["analysis_object"] is None
    assert data["growth_card"] is None
    assert data["response"]

    generate_resp = client.post(
        "/threads/api-thread-1/cards/generate",
        json={
            "book_title": "刻意练习",
            "author": "Anders Ericsson",
            "mode": None,
        },
    )
    assert generate_resp.status_code == 200
    generated = generate_resp.json()
    assert generated["analysis_object"] is not None
    assert generated["analysis_object"]["reason"]
    assert generated["growth_card"] is not None

    memory_resp = client.get("/threads/api-thread-1/memory")
    assert memory_resp.status_code == 200
    assert len(memory_resp.json()["memory"]) >= 1

    cards_resp = client.get("/threads/api-thread-1/cards")
    assert cards_resp.status_code == 200
    assert len(cards_resp.json()["cards"]) >= 1

    upload_resp = client.post(
        "/documents/upload",
        files={"file": ("note.txt", b"hello reading", "text/plain")},
    )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    assert upload_data["filename"] == "note.txt"
    assert upload_data["storage_backend"] == "local"
