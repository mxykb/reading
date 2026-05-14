from pathlib import Path

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.persistence.chat_repository import InMemoryChatRepository
from app.services.archive_storage import ArchiveStorage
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


def test_archive_current_thread_persists_user_archive_payload(tmp_path: Path) -> None:
    storage_config = {"storage": {"backend": "local", "local_dir": str(tmp_path)}}
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            archive_storage=ArchiveStorage(storage_config),
        ),
        document_storage=DocumentStorage(storage_config),
        auth_enabled=False,
    )
    client = TestClient(app)

    first = client.post(
        "/chat",
        json={
            "thread_id": "archive-thread-1",
            "message": "我觉得复盘方法论的关键，是把行动和反馈连起来。",
            "book_title": "刻意练习",
            "author": "Anders Ericsson",
            "mode": None,
        },
    )
    assert first.status_code == 200

    archive_resp = client.post(
        "/threads/archive-thread-1/archive",
        json={"book_title": "刻意练习", "author": "Anders Ericsson"},
    )
    assert archive_resp.status_code == 200
    archived = archive_resp.json()["archive"]
    assert archived["user_id"] == "default-user"
    assert archived["source_session_id"] == "archive-thread-1"
    assert archived["source_session_title"] == "我觉得复盘方法论的关键，是把行动和反馈连起来。"
    assert archived["source_segment_id"]
    assert archived["segment_end_turn_index"] == 1
    assert archived["archive_kind"] == "manual"
    assert "阶段性归档" in archived["title"]
    assert "行动" in archived["content"]
    assert "user:" in archived["session_summary"]
    assert archived["object_name"].endswith(".json")
    assert archived["storage_backend"] == "local"

    archives_resp = client.get("/archives")
    assert archives_resp.status_code == 200
    archives = archives_resp.json()["archives"]
    assert [item["id"] for item in archives] == [archived["id"]]
    assert archives[0]["content"] == archived["content"]
    assert archives[0]["session_summary"] == archived["session_summary"]


def test_archive_empty_thread_returns_clear_client_error(tmp_path: Path) -> None:
    storage_config = {"storage": {"backend": "local", "local_dir": str(tmp_path)}}
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            archive_storage=ArchiveStorage(storage_config),
        ),
        document_storage=DocumentStorage(storage_config),
        auth_enabled=False,
    )
    client = TestClient(app)

    archive_resp = client.post(
        "/threads/missing-thread/archive",
        json={"book_title": None, "author": None},
    )

    assert archive_resp.status_code == 400
    assert archive_resp.json()["detail"] == "当前会话还没有内容，无法归档。"


def test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage() -> None:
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

    payload = {
        "view": "plans",
        "todaySort": "priority-desc",
        "selectedDate": "2026-05-14",
        "calendarYear": 2026,
        "calendarMonth": 4,
        "planSelectionMode": True,
        "selectedPlanIds": ["plan-1"],
        "templates": [
            {
                "id": "tpl-1",
                "title": "深度阅读",
                "priority": "high",
                "duration": 45,
                "tag": "读书",
                "color": "#5f79d6",
                "icon": "menu_book",
                "note": "每天至少 45 分钟",
                "createdAt": "2026-05-14T00:00:00.000Z",
                "updatedAt": "2026-05-14T00:00:00.000Z",
            }
        ],
        "plans": [
            {
                "id": "plan-1",
                "templateId": "tpl-1",
                "title": "今晚阅读",
                "startAt": "2026-05-14T12:00:00.000Z",
                "cycle": "once",
                "priority": "high",
                "duration": 45,
                "color": "#5f79d6",
                "icon": "menu_book",
                "note": "先读一章",
                "tag": "读书",
                "progressByDate": {"2026-05-14": "done"},
                "createdAt": "2026-05-14T00:00:00.000Z",
                "updatedAt": "2026-05-14T01:00:00.000Z",
                "isDeleted": False,
                "deletedAt": None,
            }
        ],
    }
    save_resp = client.put("/tasks/state", json={"state": payload})
    assert save_resp.status_code == 200
    state = save_resp.json()["state"]
    assert state["templates"][0]["id"] == "tpl-1"
    assert state["plans"][0]["id"] == "plan-1"
    assert state["plans"][0]["progressByDate"]["2026-05-14"] == "done"

    # 计划相关数据已经拆分到独立结构，state_json 只保留界面状态字段。
    ui_state = chat_repo._task_center_states["default-user"].state
    assert "templates" not in ui_state
    assert "plans" not in ui_state
    assert chat_repo._task_templates["default-user"]["tpl-1"]["title"] == "深度阅读"
    assert chat_repo._task_plans["default-user"]["plan-1"]["title"] == "今晚阅读"
    assert chat_repo._task_plan_progress["default-user"][("plan-1", "2026-05-14")] == "done"

    load_resp = client.get("/tasks/state")
    assert load_resp.status_code == 200
    loaded = load_resp.json()["state"]
    assert loaded["view"] == "plans"
    assert loaded["selectedPlanIds"] == ["plan-1"]
    assert loaded["plans"][0]["progressByDate"]["2026-05-14"] == "done"
