from fastapi.testclient import TestClient

from app.auth import hash_password
from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_frontend_login_page_and_assets() -> None:
    # 直接用测试里可复现的明文密码生成 hash，避免依赖难以辨认的硬编码密文。
    encoded = hash_password("test-pass", salt=b"0123456789abcdef")
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_password_hash=encoded,
        auth_session_secret="test-session-secret",
    )
    client = TestClient(app)

    root = client.get("/", follow_redirects=False)
    assert root.status_code in (302, 303, 307)
    assert root.headers.get("location") == "/login"

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "读书成长助手" in login_page.text
    assert "/assets/favicon.png" in login_page.text
    assert "login-card" in login_page.text

    favicon = client.get("/assets/favicon.png")
    assert favicon.status_code == 200
    assert favicon.headers["content-type"].startswith("image/png")

    favicon_root = client.get("/favicon.ico")
    assert favicon_root.status_code == 200
    assert favicon_root.headers["content-type"].startswith("image/png")

    # 通过真实登录流程拿到 session，确保首页断言覆盖的是生产态访问路径。
    login = client.post("/auth/login", json={"password": "test-pass"})
    assert login.status_code == 200

    home_page = client.get("/", follow_redirects=False)
    assert home_page.status_code == 200
    assert "/assets/favicon.png" in home_page.text
    assert "brand-mark" not in home_page.text
    assert "workspace-shell" in home_page.text
    assert "context-panel" in home_page.text
    assert "stage-panel" in home_page.text
    assert 'data-coming-soon="archive"' in home_page.text
    assert 'data-coming-soon="insights"' in home_page.text
    assert 'data-coming-soon="history"' in home_page.text
    assert 'id="help-btn"' in home_page.text
    assert 'id="help-modal"' in home_page.text
    assert 'id="help-modal-close"' in home_page.text
    assert 'id="thread-id"' not in home_page.text
    assert 'id="api-base"' not in home_page.text
    assert 'id="mode"' not in home_page.text
    assert 'id="generate-card-btn"' not in home_page.text
    assert 'id="refresh-btn"' not in home_page.text
    assert 'id="cards-list"' not in home_page.text
    assert 'id="archives-list"' in home_page.text

    script = client.get("/assets/login.js")
    assert script.status_code == 200
    assert "doLogin" in script.text

    app_script = client.get("/assets/app.js")
    assert app_script.status_code == 200
    assert "/ws/chat" in app_script.text
    assert "new WebSocket" in app_script.text
    assert "__admin" not in app_script.text
    assert "api-base" not in app_script.text
    assert "thread-id" not in app_script.text
    assert "generateCard" not in app_script.text
    assert "refreshCards" not in app_script.text
    assert "/cards/generate" not in app_script.text
    user_bubble_index = app_script.text.find('appendMessage("user", message)')
    websocket_send_index = app_script.text.find("const data = await sendChatOverWebSocket")
    assert user_bubble_index != -1
    assert websocket_send_index != -1
    assert user_bubble_index < websocket_send_index
    assert "loadSessions" in app_script.text
    assert "loadThreadMessages" in app_script.text
    assert "loadArchives" in app_script.text
    assert "deleteThread" in app_script.text
    assert "showComingSoon" in app_script.text
    assert "功能正在实现中" in app_script.text
    assert "/help/user-manual" in app_script.text
    assert "openHelpModal" in app_script.text
    assert "closeHelpModal" in app_script.text
    assert "/archives" in app_script.text
    assert "DELETE" in app_script.text
    assert "/threads/${encodeURIComponent(threadId)}/messages" in app_script.text

    help_html = client.get("/help/user-manual")
    assert help_html.status_code == 200
    assert "text/html" in help_html.headers["content-type"]
    assert "<h1>读书成长助手用户手册</h1>" in help_html.text
    assert "/help/assets/images/user-manual/login.png" in help_html.text
    assert "当前已经可以使用的功能" in help_html.text

    help_image = client.get("/help/assets/images/user-manual/login.png")
    assert help_image.status_code == 200
    assert help_image.headers["content-type"].startswith("image/png")

    styles = client.get("/assets/styles.css")
    assert styles.status_code == 200
    styles_text = styles.text.replace("\r\n", "\n")
    assert '--context-width: 320px;' in styles_text
    assert ".workspace-shell {\n  min-height: 100vh;\n  display: grid;\n  grid-template-columns: var(--rail-width) var(--context-width) minmax(0, 1fr);" in styles_text
    assert ".stage-panel {\n  min-width: 0;\n  min-height: 100vh;\n  display: flex;" in styles_text
    assert ".chat-stream {\n  flex: 1 1 auto;\n  overflow: auto;" in styles_text
    assert ".admin-shell {\n  min-height: 100vh;\n  display: grid;\n  grid-template-columns: 280px minmax(0, 1fr);" in styles_text

    admin_page = client.get("/__admin")
    assert admin_page.status_code == 200
    assert "admin-app" in admin_page.text
    assert "admin-shell" in admin_page.text
    assert "/assets/favicon.png" in admin_page.text
    assert "brand-mark" not in admin_page.text

    admin_script = client.get("/assets/admin.js")
    assert admin_script.status_code == 200
    assert "/admin/users" in admin_script.text
