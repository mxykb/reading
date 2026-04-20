from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService


def test_frontend_static_page_and_assets() -> None:
    app = create_app(service=ReadingService(llm=MockReadingCoachLLM()))
    client = TestClient(app)

    page = client.get("/")
    assert page.status_code == 200
    assert "读书成长助手" in page.text
    assert "chat-form" in page.text

    script = client.get("/app.js")
    assert script.status_code == 200
    assert "submitChat" in script.text

    styles = client.get("/styles.css")
    assert styles.status_code == 200
    assert "--accent" in styles.text
