from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.persistence.chat_repository import InMemoryChatRepository
from app.services.reading_service import ReadingService


def test_default_user_and_chat_messages_are_persisted_for_thread_switching() -> None:
    chat_repo = InMemoryChatRepository()
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=chat_repo,
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    current_user = client.get("/users/current")
    assert current_user.status_code == 200
    assert current_user.json()["user"] == {
        "id": "default-user",
        "username": "default",
        "display_name": "默认用户",
    }

    first = client.post(
        "/chat",
        json={
            "thread_id": "thread-persist-1",
            "message": "你知道毛泽东的论持久战这本书吗",
            "book_title": "论持久战",
            "author": "毛泽东",
            "mode": None,
        },
    )
    assert first.status_code == 200

    threads = client.get("/threads")
    assert threads.status_code == 200
    thread_rows = threads.json()["threads"]
    assert len(thread_rows) == 1
    assert thread_rows[0]["id"] == "thread-persist-1"
    assert thread_rows[0]["user_id"] == "default-user"
    assert thread_rows[0]["title"] == "你知道毛泽东的论持久战这本书吗"
    assert thread_rows[0]["message_count"] == 2
    assert thread_rows[0]["last_message_at"]

    messages = client.get("/threads/thread-persist-1/messages")
    assert messages.status_code == 200
    message_rows = messages.json()["messages"]
    assert [item["role"] for item in message_rows] == ["user", "assistant"]
    assert message_rows[0]["session_id"] == "thread-persist-1"
    assert message_rows[0]["user_id"] == "default-user"
    assert message_rows[0]["content"] == "你知道毛泽东的论持久战这本书吗"
    assert message_rows[0]["created_at"]
    assert message_rows[1]["session_id"] == "thread-persist-1"
    assert message_rows[1]["user_id"] == "MockReadingCoachLLM"
    assert message_rows[1]["created_at"]


def test_websocket_chat_persists_messages_and_can_continue_existing_thread() -> None:
    chat_repo = InMemoryChatRepository()
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=chat_repo,
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "thread-ws-persist",
                "message": "第一轮：我想理解持久战。",
                "book_title": "论持久战",
                "author": "毛泽东",
                "mode": None,
            }
        )
        while websocket.receive_json()["type"] != "done":
            pass

    second = client.post(
        "/chat",
        json={
            "thread_id": "thread-ws-persist",
            "message": "继续刚才的话题，给我一个问题。",
            "book_title": "论持久战",
            "author": "毛泽东",
            "mode": None,
        },
    )
    assert second.status_code == 200

    messages = client.get("/threads/thread-ws-persist/messages").json()["messages"]
    assert len(messages) == 4
    assert messages[0]["content"] == "第一轮：我想理解持久战。"
    assert messages[2]["content"] == "继续刚才的话题，给我一个问题。"

