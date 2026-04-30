from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_frontend_login_page_and_assets() -> None:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_password_hash="pbkdf2_sha256$390000$Xuk222I80CVzoZwOS_CU_w==$F0Pf1f0KxbzYFXApX3phRj6PiPmNidNfCByVS1Kamwg=",
        auth_session_secret="test-session-secret",
    )
    client = TestClient(app)

    root = client.get("/", follow_redirects=False)
    assert root.status_code in (302, 303, 307)
    assert root.headers.get("location") == "/login"

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "登录读书成长助手" in login_page.text

    script = client.get("/assets/login.js")
    assert script.status_code == 200
    assert "doLogin" in script.text

    app_script = client.get("/assets/app.js")
    assert app_script.status_code == 200
    assert "/ws/chat" in app_script.text
    assert "new WebSocket" in app_script.text
    assert "__admin" not in app_script.text
    user_bubble_index = app_script.text.find('appendMessage("user", message)')
    websocket_send_index = app_script.text.find("const data = await sendChatOverWebSocket")
    assert user_bubble_index != -1
    assert websocket_send_index != -1
    assert user_bubble_index < websocket_send_index
    assert "loadSessions" in app_script.text
    assert "loadThreadMessages" in app_script.text
    assert "/threads/${encodeURIComponent(threadId)}/messages" in app_script.text

    styles = client.get("/assets/styles.css")
    assert styles.status_code == 200
    styles_text = styles.text.replace("\r\n", "\n")
    assert "--accent" in styles_text
    assert ".app-shell {\n  height: 100vh;\n  display: grid;\n  grid-template-columns: 340px minmax(0, 1fr);\n  grid-template-rows: minmax(0, 1fr);" in styles_text
    assert ".chat-panel {\n  min-width: 0;\n  min-height: 0;\n  height: 100%;" in styles_text
    assert ".chat-stream {\n  min-height: 0;" in styles_text

    admin_page = client.get("/__admin")
    assert admin_page.status_code == 200
    assert "admin-app" in admin_page.text

    admin_script = client.get("/assets/admin.js")
    assert admin_script.status_code == 200
    assert "/admin/users" in admin_script.text
