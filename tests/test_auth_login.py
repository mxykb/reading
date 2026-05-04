from fastapi.testclient import TestClient

from app.auth import hash_password
from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_password_login_protects_home_and_chat() -> None:
    encoded = hash_password("test-pass", salt=b"0123456789abcdef")
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_password_hash=encoded,
        auth_session_secret="test-session-secret",
    )
    client = TestClient(app)

    root_before_login = client.get("/", follow_redirects=False)
    assert root_before_login.status_code in (302, 303, 307)
    assert root_before_login.headers.get("location") == "/login"

    chat_before_login = client.post(
        "/chat",
        json={
            "thread_id": "auth-test",
            "message": "摘抄：知行合一。",
            "book_title": "传习录",
            "author": "王阳明",
            "mode": None,
        },
    )
    assert chat_before_login.status_code == 401

    bad_login = client.post("/auth/login", json={"password": "wrong-pass"})
    assert bad_login.status_code == 401

    good_login = client.post("/auth/login", json={"password": "test-pass"})
    assert good_login.status_code == 200
    assert good_login.json()["success"] is True

    root_after_login = client.get("/")
    assert root_after_login.status_code == 200
    assert "chat-form" in root_after_login.text
    assert "new-thread-btn" in root_after_login.text
    assert "generate-card-btn" not in root_after_login.text

    chat_after_login = client.post(
        "/chat",
        json={
            "thread_id": "auth-test",
            "message": "摘抄：知行合一。",
            "book_title": "传习录",
            "author": "王阳明",
            "mode": None,
        },
    )
    assert chat_after_login.status_code == 200

    logout = client.post("/auth/logout")
    assert logout.status_code == 200

    chat_after_logout = client.post(
        "/chat",
        json={
            "thread_id": "auth-test",
            "message": "摘抄：知行合一。",
            "book_title": "传习录",
            "author": "王阳明",
            "mode": None,
        },
    )
    assert chat_after_logout.status_code == 401
