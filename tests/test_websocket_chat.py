from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM, RegistryReadingCoachLLM
from app.main import create_app
from app.services.archive_storage import ArchiveStorage
from app.services.reading_service import ReadingService
from tests.auth_helpers import CaptureEmailSender, register_user_via_api


def test_websocket_chat_streams_response_and_keeps_conversation_for_cards() -> None:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "ws-thread-1",
                "message": "你知道毛泽东的论持久战这本书吗",
                "book_title": "论持久战",
                "author": "毛泽东",
                "mode": None,
            }
        )

        accepted = websocket.receive_json()
        assert accepted == {"type": "accepted", "thread_id": "ws-thread-1"}

        chunks: list[str] = []
        done = None
        while done is None:
            event = websocket.receive_json()
            if event["type"] == "chunk":
                chunks.append(event["content"])
            elif event["type"] == "done":
                done = event

        streamed_response = "".join(chunks)
        assert streamed_response
        assert done["thread_id"] == "ws-thread-1"
        assert done["response"] == streamed_response
        assert done["analysis_object"] is None
        assert done["growth_card"] is None

    generate_resp = client.post(
        "/threads/ws-thread-1/cards/generate",
        json={"book_title": "论持久战", "author": "毛泽东", "mode": None},
    )
    assert generate_resp.status_code == 200
    assert generate_resp.json()["growth_card"] is not None


def test_websocket_chat_requires_login_when_auth_enabled() -> None:
    sender = CaptureEmailSender()
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as websocket:
        event = websocket.receive_json()

    assert event == {"type": "error", "status": 401, "detail": "Unauthorized"}

    register_user_via_api(client, sender)

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "ws-auth-ok",
                "message": "帮我梳理这一段的关键意思",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "ws-auth-ok"}


class FlakyStreamModel:
    def __init__(self) -> None:
        self.calls = 0

    def stream(self, prompt: str):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("Connection error.")
        yield SimpleNamespace(content="连接恢复后的回答")


def test_websocket_chat_retries_transient_model_connection_error() -> None:
    model = FlakyStreamModel()
    app = create_app(
        service=ReadingService(llm=RegistryReadingCoachLLM(llm=model, retry_delay_seconds=0)),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "ws-thread-retry",
                "message": "你读过马伯庸的《太白金星有点烦》吗",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )

        assert websocket.receive_json() == {"type": "accepted", "thread_id": "ws-thread-retry"}
        events = []
        done = None
        while done is None:
            event = websocket.receive_json()
            events.append(event)
            if event["type"] in {"done", "error"}:
                done = event

    assert model.calls == 2
    assert all(event["type"] != "error" for event in events)
    assert done["response"] == "连接恢复后的回答"


def test_websocket_chat_archive_intent_creates_user_archive(tmp_path) -> None:
    storage_config = {"storage": {"backend": "local", "local_dir": str(tmp_path)}}
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            archive_storage=ArchiveStorage(storage_config),
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "ws-archive-thread",
                "message": "我现在理解的方法论是：行动之后立刻反馈。",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        while websocket.receive_json()["type"] != "done":
            pass

        websocket.send_json(
            {
                "thread_id": "ws-archive-thread",
                "message": "把这个想法归档一下",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "ws-archive-thread"}
        done = None
        while done is None:
            event = websocket.receive_json()
            if event["type"] == "done":
                done = event

    assert "已为你完成这次阶段性归档" in done["response"]
    assert done["archive"]["source_session_id"] == "ws-archive-thread"
    assert done["archive"]["source_segment_id"]
    assert done["archive"]["segment_end_turn_index"] == 1
    assert done["archive"]["archive_kind"] == "manual"
    archives = client.get("/archives")
    assert archives.status_code == 200
    rows = archives.json()["archives"]
    assert len(rows) == 1
    assert "行动" in rows[0]["content"]
    assert rows[0]["source_session_id"] == "ws-archive-thread"

