from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.auth import hash_password
from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.persistence.chat_repository import InMemoryChatRepository
from app.services.reading_service import ReadingService
from tests.auth_helpers import CaptureEmailSender, login_user_via_api, register_user_via_api


def build_admin_client() -> tuple[TestClient, InMemoryChatRepository, CaptureEmailSender]:
    chat_repo = InMemoryChatRepository()
    sender = CaptureEmailSender()
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=chat_repo,
        ),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        admin_password_hash=hash_password("admin-pass", salt=b"fedcba9876543210"),
        email_sender=sender,
    )
    client = TestClient(app)
    register_user_via_api(client, sender, email="reader@example.com", password="user-pass")
    client.post("/auth/logout")
    return client, chat_repo, sender


def test_admin_apis_require_separate_admin_password_and_expose_turn_analytics() -> None:
    client, _, _ = build_admin_client()

    login_user_via_api(client, email="reader@example.com", password="user-pass")

    blocked_users = client.get("/admin/users")
    assert blocked_users.status_code == 401

    chat = client.post(
        "/chat",
        json={
            "thread_id": "admin-thread-1",
            "message": "What does this passage ask me to do next?",
            "book_title": "The Practice",
            "author": "Reader",
            "mode": None,
        },
    )
    assert chat.status_code == 200

    admin_page = client.get("/__admin")
    assert admin_page.status_code == 200
    assert "admin-app" in admin_page.text
    assert "/assets/admin.js" in admin_page.text

    bad_admin_login = client.post("/admin/auth/login", json={"password": "user-pass"})
    assert bad_admin_login.status_code == 401

    good_admin_login = client.post("/admin/auth/login", json={"password": "admin-pass"})
    assert good_admin_login.status_code == 200
    assert good_admin_login.json()["success"] is True

    users = client.get("/admin/users")
    assert users.status_code == 200
    user_rows = users.json()["users"]
    assert len(user_rows) == 1
    # 后台应返回当前真实注册用户，而不是旧的默认占位用户。
    assert user_rows[0]["username"] == "reader@example.com"
    assert user_rows[0]["session_count"] == 1
    assert user_rows[0]["turn_count"] == 1
    assert user_rows[0]["total_tokens"] > 0
    assert user_rows[0]["avg_duration_ms"] >= 0

    user_id = user_rows[0]["id"]
    sessions = client.get(f"/admin/users/{user_id}/sessions")
    assert sessions.status_code == 200
    session_rows = sessions.json()["sessions"]
    assert len(session_rows) == 1
    assert session_rows[0]["id"] == "admin-thread-1"
    assert session_rows[0]["turn_count"] == 1
    assert session_rows[0]["total_tokens"] > 0

    turns = client.get("/admin/sessions/admin-thread-1/turns")
    assert turns.status_code == 200
    turn_rows = turns.json()["turns"]
    assert len(turn_rows) == 1
    assert turn_rows[0]["user_message"]["content"] == "What does this passage ask me to do next?"
    assert turn_rows[0]["assistant_message"]["role"] == "assistant"
    assert turn_rows[0]["mode"] == "excerpt_reflection"
    assert turn_rows[0]["prompt_tokens"] > 0
    assert turn_rows[0]["completion_tokens"] > 0
    assert turn_rows[0]["total_tokens"] == turn_rows[0]["prompt_tokens"] + turn_rows[0]["completion_tokens"]
    assert turn_rows[0]["duration_ms"] >= 0


def test_admin_gate_chat_messages_are_not_persisted_or_sent_to_model() -> None:
    client, _, _ = build_admin_client()
    login_user_via_api(client, email="reader@example.com", password="user-pass")

    gate = client.post(
        "/chat",
        json={
            "thread_id": "admin-gate-thread",
            "message": "我要进入后台",
            "book_title": None,
            "author": None,
            "mode": None,
        },
    )
    assert gate.status_code == 200
    assert "后台密码" in gate.json()["response"]

    password = client.post(
        "/chat",
        json={
            "thread_id": "admin-gate-thread",
            "message": "admin-pass",
            "book_title": None,
            "author": None,
            "mode": None,
        },
    )
    assert password.status_code == 200
    assert "/__admin" in password.json()["response"]

    messages = client.get("/threads/admin-gate-thread/messages")
    assert messages.status_code == 200
    assert messages.json()["messages"] == []

    threads = client.get("/threads")
    assert threads.status_code == 200
    assert all(item["id"] != "admin-gate-thread" for item in threads.json()["threads"])


def test_websocket_admin_gate_does_not_persist_messages() -> None:
    client, _, _ = build_admin_client()
    login_user_via_api(client, email="reader@example.com", password="user-pass")

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "admin-gate-ws",
                "message": "我要进入后台",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "admin-gate-ws"}
        gate_done = websocket.receive_json()
        assert gate_done["type"] == "done"
        assert "后台密码" in gate_done["response"]

        websocket.send_json(
            {
                "thread_id": "admin-gate-ws",
                "message": "admin-pass",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "admin-gate-ws"}
        password_done = websocket.receive_json()
        assert password_done["type"] == "done"
        assert "/__admin" in password_done["response"]
        admin_link = password_done["response"].split("隐藏后台地址：", 1)[1]

    messages = client.get("/threads/admin-gate-ws/messages")
    assert messages.status_code == 200
    assert messages.json()["messages"] == []

    ticket = parse_qs(urlparse(admin_link).query)["ticket"][0]
    ticket_login = client.post("/admin/auth/ticket", json={"token": ticket})
    assert ticket_login.status_code == 200

    admin_status = client.get("/admin/auth/status")
    assert admin_status.status_code == 200
    assert admin_status.json()["success"] is True


def test_websocket_admin_gate_survives_frontend_per_message_connections() -> None:
    client, _, _ = build_admin_client()
    login_user_via_api(client, email="reader@example.com", password="user-pass")

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "admin-gate-new-socket",
                "message": "我要进入后台",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "admin-gate-new-socket"}
        gate_done = websocket.receive_json()
        assert gate_done["type"] == "done"
        assert "后台密码" in gate_done["response"]

    with client.websocket_connect("/ws/chat") as websocket:
        websocket.send_json(
            {
                "thread_id": "admin-gate-new-socket",
                "message": "admin-pass",
                "book_title": None,
                "author": None,
                "mode": None,
            }
        )
        assert websocket.receive_json() == {"type": "accepted", "thread_id": "admin-gate-new-socket"}
        second_events = []
        done = None
        while done is None:
            event = websocket.receive_json()
            second_events.append(event)
            if event["type"] == "done":
                done = event

    assert "/__admin" in done["response"]
    assert all(event["type"] != "chunk" for event in second_events)

    messages = client.get("/threads/admin-gate-new-socket/messages")
    assert messages.status_code == 200
    assert messages.json()["messages"] == []


def test_admin_memory_endpoints_expose_structured_memory_records() -> None:
    client, _, _ = build_admin_client()
    login_user_via_api(client, email="reader@example.com", password="user-pass")

    for index in range(20):
        chat = client.post(
            "/chat",
            json={
                "thread_id": "memory-admin-thread",
                "message": f"第{index + 1}轮，我希望你以后给我更具体的行动建议，并提醒我做反馈。",
                "book_title": "Reading Memory",
                "author": "Tester",
                "mode": None,
            },
        )
        assert chat.status_code == 200

    assert client.post("/admin/auth/login", json={"password": "admin-pass"}).status_code == 200

    users = client.get("/admin/users")
    assert users.status_code == 200
    user_rows = users.json()["users"]
    assert len(user_rows) == 1
    user_id = user_rows[0]["id"]

    facts = client.get(f"/admin/users/{user_id}/long-term-facts")
    assert facts.status_code == 200
    fact_rows = facts.json()["facts"]
    assert len(fact_rows) >= 1
    assert any("更具体的行动建议" in item["content"] for item in fact_rows)

    records = client.get("/admin/sessions/memory-admin-thread/memory-records")
    assert records.status_code == 200
    payload = records.json()
    assert len(payload["segments"]) == 1
    assert payload["segments"][0]["thread_id"] == "memory-admin-thread"
    assert len(payload["turn_memory_evaluations"]) == 20
    assert payload["turn_memory_evaluations"][0]["conversation_quality_score"] >= 0
    assert len(payload["phase_memories"]) == 1
    assert payload["phase_memories"][0]["source_turn_count"] == 20
