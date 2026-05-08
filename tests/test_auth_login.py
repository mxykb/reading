from time import sleep

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService
from tests.auth_helpers import CaptureEmailSender, login_user_via_api, register_user_via_api


def test_email_registration_and_login_protect_home_and_chat() -> None:
    sender = CaptureEmailSender()
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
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

    register_user_via_api(client, sender)

    current_user = client.get("/users/current")
    assert current_user.status_code == 200
    assert current_user.json()["user"]["username"] == "reader@example.com"

    root_after_register = client.get("/")
    assert root_after_register.status_code == 200
    assert "chat-form" in root_after_register.text
    assert "new-thread-btn" in root_after_register.text

    chat_after_register = client.post(
        "/chat",
        json={
            "thread_id": "auth-test",
            "message": "摘抄：知行合一。",
            "book_title": "传习录",
            "author": "王阳明",
            "mode": None,
        },
    )
    assert chat_after_register.status_code == 200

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

    bad_login = client.post(
        "/auth/login",
        json={"email": "reader@example.com", "password": "wrong-pass"},
    )
    assert bad_login.status_code == 401

    login_user_via_api(client)

    chat_after_login = client.post(
        "/chat",
        json={
            "thread_id": "auth-test",
            "message": "继续刚才的阅读问题。",
            "book_title": "传习录",
            "author": "王阳明",
            "mode": None,
        },
    )
    assert chat_after_login.status_code == 200

    auth_service = client.app.state.user_auth_service
    account = auth_service.get_auth_account_by_email("reader@example.com")
    assert account is not None
    assert account.password_hash != "ReaderPass_2026!"


def test_registration_code_expiry_and_rate_limits() -> None:
    sender = CaptureEmailSender()
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
        registration_code_ttl_seconds=1,
        registration_resend_cooldown_seconds=60,
        registration_ip_hourly_limit=2,
    )
    client = TestClient(app)

    first_send = client.post("/auth/register/send-code", json={"email": "reader@example.com"})
    assert first_send.status_code == 200
    assert sender.messages[-1].expires_in_seconds == 1

    second_send_same_email = client.post("/auth/register/send-code", json={"email": "reader@example.com"})
    assert second_send_same_email.status_code == 429

    second_email = client.post("/auth/register/send-code", json={"email": "reader2@example.com"})
    assert second_email.status_code == 200

    third_email_same_ip = client.post("/auth/register/send-code", json={"email": "reader3@example.com"})
    assert third_email_same_ip.status_code == 429

    expiring_sender = CaptureEmailSender()
    expiring_app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=expiring_sender,
        registration_code_ttl_seconds=1,
        registration_resend_cooldown_seconds=0,
        registration_ip_hourly_limit=10,
    )
    expiring_client = TestClient(expiring_app)

    send_code = expiring_client.post("/auth/register/send-code", json={"email": "late@example.com"})
    assert send_code.status_code == 200
    code = expiring_sender.last_code_for("late@example.com")
    sleep(1.2)

    expired_register = expiring_client.post(
        "/auth/register",
        json={
            "email": "late@example.com",
            "code": code,
            "password": "ReaderPass_2026!",
            "confirm_password": "ReaderPass_2026!",
        },
    )
    assert expired_register.status_code == 400
