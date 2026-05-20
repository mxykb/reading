from pathlib import Path
from time import sleep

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
        "calendarDrawerSort": "priority-asc",
        "dailyRecordDate": "2026-05-14",
        "dailyRecords": {
            "2026-05-14": {
                "status": {
                    "mood": "平静",
                    "energy": "尚可",
                    "focus": "较专注",
                    "completion": "还不错",
                    "summary": "节奏稳定，有一点小疲惫。",
                },
                "actions": [
                    {
                        "id": "daily-a1",
                        "title": "晚饭后散步",
                        "category": "生活",
                        "time": "20:10",
                        "status": "done",
                        "note": "走了 25 分钟",
                        "source_type": "manual",
                        "task_id": "",
                    }
                ],
                "journal": {"happened": "今天把一本书看完了。", "thoughts": "完成一件小事后，情绪明显更稳。"},
                "emotion": {"main": "平静", "trigger": "工作进度可控", "behavior": "按计划执行", "thought": "慢一点也没关系"},
                "review": {"good": "按时收尾", "improve": "午后分心", "quote": "耐心是长期主义的起点", "tomorrow": "先做最难的一件事"},
            }
        },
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

    # 任务/每日记录已拆分到独立结构，state_json 只保留任务中心界面状态字段。
    ui_state = chat_repo._task_center_states["default-user"].state
    assert "templates" not in ui_state
    assert "plans" not in ui_state
    assert "dailyRecordDate" not in ui_state
    assert "dailyRecords" not in ui_state
    assert chat_repo._task_templates["default-user"]["tpl-1"]["title"] == "深度阅读"
    assert chat_repo._task_plans["default-user"]["plan-1"]["title"] == "今晚阅读"
    assert chat_repo._task_plan_progress["default-user"][("plan-1", "2026-05-14")] == "done"
    assert chat_repo._daily_record_selected_date.get("default-user", "") == ""
    assert chat_repo._daily_records.get("default-user", {}) == {}

    load_resp = client.get("/tasks/state")
    assert load_resp.status_code == 200
    loaded = load_resp.json()["state"]
    assert loaded["view"] == "plans"
    assert loaded["selectedPlanIds"] == ["plan-1"]
    assert loaded["calendarDrawerSort"] == "priority-asc"
    assert "dailyRecordDate" not in loaded
    assert "dailyRecords" not in loaded
    assert loaded["plans"][0]["progressByDate"]["2026-05-14"] == "done"
    assert loaded["plans"][0]["startAt"].startswith("2026-05-14T12:00:00")
    assert not loaded["plans"][0]["startAt"].endswith("Z")


def test_daily_record_state_roundtrip_is_decoupled_from_tasks_state() -> None:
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

    daily_payload = {
        "dailyRecordDate": "2026-05-14",
        "dailyRecords": {
            "2026-05-14": {
                "status": {
                    "mood": "平静",
                    "energy": "尚可",
                    "focus": "较专注",
                    "completion": "还不错",
                    "summary": "节奏稳定，有一点小疲惫。",
                },
                "journal": {"happened": "今天把一本书看完了。", "thoughts": "完成一件小事后，情绪明显更稳。"},
                "insight": {"content": "你今天有稳定推进，继续保持。", "updated_at": "2026-05-14T12:30:00Z", "prompt_version": "v1"},
            }
        },
    }
    save_daily_resp = client.put("/daily-record/state", json={"state": daily_payload})
    assert save_daily_resp.status_code == 200
    saved_daily_state = save_daily_resp.json()["state"]
    assert saved_daily_state["dailyRecordDate"] == "2026-05-14"
    assert saved_daily_state["dailyRecords"]["2026-05-14"]["status"]["mood"] == "平静"
    assert chat_repo._daily_record_selected_date["default-user"] == "2026-05-14"
    assert chat_repo._daily_records["default-user"]["2026-05-14"]["status"]["mood"] == "平静"

    task_save_resp = client.put(
        "/tasks/state",
        json={
            "state": {
                "view": "plans",
                "templates": [],
                "plans": [],
            }
        },
    )
    assert task_save_resp.status_code == 200
    assert "dailyRecordDate" not in task_save_resp.json()["state"]
    assert "dailyRecords" not in task_save_resp.json()["state"]

    load_daily_resp = client.get("/daily-record/state")
    assert load_daily_resp.status_code == 200
    loaded_daily_state = load_daily_resp.json()["state"]
    assert loaded_daily_state["dailyRecordDate"] == "2026-05-14"
    assert loaded_daily_state["dailyRecords"]["2026-05-14"]["status"]["mood"] == "平静"


def test_tasks_goal_plan_normalizes_to_zero_duration_and_two_state_progress() -> None:
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=InMemoryChatRepository(),
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    payload = {
        "view": "plans",
        "planKindFilter": "goal",
        "plans": [
            {
                "id": "goal-1",
                "templateId": "",
                "title": "检查本周阅读目标",
                "startAt": "2026-05-20T21:00:00",
                "kind": "goal",
                "cycle": "once",
                "priority": "medium",
                "duration": 45,
                "color": "#5f79d6",
                "icon": "task_alt",
                "note": "只需要标记完成即可",
                "tag": "目标",
                "progressByDate": {"2026-05-20": "in_progress"},
                "createdAt": "2026-05-18T00:00:00.000Z",
                "updatedAt": "2026-05-18T00:00:00.000Z",
                "isDeleted": False,
                "deletedAt": None,
            }
        ],
    }

    save_resp = client.put("/tasks/state", json={"state": payload})
    assert save_resp.status_code == 200
    state = save_resp.json()["state"]
    plan = state["plans"][0]
    assert plan["kind"] == "goal"
    assert plan["duration"] == 0
    assert plan["progressByDate"]["2026-05-20"] == "todo"
    assert state["planKindFilter"] == "goal"

    loaded = client.get("/tasks/state").json()["state"]["plans"][0]
    assert loaded["kind"] == "goal"
    assert loaded["duration"] == 0
    assert loaded["progressByDate"]["2026-05-20"] == "todo"


def test_daily_record_insight_endpoint_returns_text_and_metadata() -> None:
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=InMemoryChatRepository(),
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    resp = client.post(
        "/daily-record/insight",
        json={
            "date": "2026-05-19",
            "status": {
                "mood": "焦虑",
                "energy": "偏低",
                "focus": "容易分心",
                "completion": "有些遗憾",
                "summary": "事情很多，节奏有点乱。",
            },
            "journal": {
                "happened": "下午被两次临时会议打断。",
                "thoughts": "担心自己无法按计划收尾。",
            },
            "review": {
                "good": "至少把核心任务开了头。",
                "improve": "切换任务太频繁。",
                "quote": "先稳住，再前进。",
                "tomorrow": "上午先完成最难的一件事。",
            },
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["prompt_version"] == "daily-record-insight-v1"
    assert isinstance(payload["insight"], str)
    assert len(payload["insight"].strip()) > 40
    assert payload["generated_at"]


def test_daily_record_insight_websocket_returns_stream_and_done() -> None:
    app = create_app(
        service=ReadingService(
            llm=MockReadingCoachLLM(),
            chat_repository=InMemoryChatRepository(),
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/daily-record/insight") as ws:
        ws.send_json(
            {
                "action": "generate",
                "date": "2026-05-20",
                "status": {
                    "mood": "平静",
                    "energy": "尚可",
                    "focus": "较专注",
                    "completion": "还不错",
                    "summary": "整体节奏稳定。",
                },
                "journal": {
                    "happened": "晚上按计划完成阅读。",
                    "thoughts": "有一点疲惫，但完成后更踏实。",
                },
            }
        )
        accepted = ws.receive_json()
        assert accepted["type"] == "accepted"
        assert accepted["action"] == "generate"

        chunks: list[str] = []
        done_event = None
        for _ in range(12):
            event = ws.receive_json()
            if event["type"] == "chunk":
                chunks.append(event["content"])
                continue
            if event["type"] == "done":
                done_event = event
                break
        assert done_event is not None
        assert done_event["prompt_version"] == "daily-record-insight-v1"
        assert done_event["generated_at"]
        assert isinstance(done_event["insight"], str)
        assert len(done_event["insight"].strip()) > 40
        if chunks:
            assert "".join(chunks) == done_event["insight"]


def test_tasks_ai_parse_returns_editable_drafts_without_persistence() -> None:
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

    save_resp = client.put(
        "/tasks/state",
        json={
            "state": {
                "templates": [
                    {
                        "id": "tpl-reading",
                        "title": "深度阅读",
                        "priority": "high",
                        "duration": 45,
                        "tag": "读书",
                        "color": "#5f79d6",
                        "icon": "menu_book",
                        "note": "每天读一章",
                        "createdAt": "2026-05-14T00:00:00.000Z",
                        "updatedAt": "2026-05-14T00:00:00.000Z",
                    }
                ],
                "plans": [],
            }
        },
    )
    assert save_resp.status_code == 200

    parse_resp = client.post(
        "/tasks/ai-parse",
        json={"text": "我每天下午三点都要打球半小时"},
    )
    assert parse_resp.status_code == 200
    payload = parse_resp.json()
    assert payload["parsed"]["title"] == "打球"
    assert payload["parsed"]["tag"] == "运动"
    assert payload["parsed"]["cycle"] == "daily"
    assert payload["parsed"]["time"] == "15:00"
    assert payload["parsed"]["duration"] == 30
    assert payload["parsed"]["priority"] == "medium"
    assert payload["template_match"]["matched"] is False
    assert payload["template_draft"]["title"] == "打球"
    assert payload["plan_draft"]["cycle"] == "daily"
    assert payload["plan_draft"]["time"] == "15:00"
    assert payload["plan_draft"]["duration"] == 30
    assert payload["plan_draft"]["startDate"]

    # /tasks/ai-parse 只返回草稿，不应直接写入模板/计划关系表。
    assert chat_repo._task_plans.get("default-user", {}) == {}

    match_resp = client.post(
        "/tasks/ai-parse",
        json={"text": "我每天晚上八点都要深度阅读45分钟"},
    )
    assert match_resp.status_code == 200
    matched_payload = match_resp.json()
    assert matched_payload["template_match"]["matched"] is True
    assert matched_payload["template_match"]["templateId"] == "tpl-reading"
    assert matched_payload["plan_draft"]["templateId"] == "tpl-reading"


def test_tasks_ai_websocket_generate_create_confirm_roundtrip() -> None:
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

    client.put(
        "/tasks/state",
        json={
            "state": {
                "templates": [
                    {
                        "id": "tpl-existing",
                        "title": "深度阅读",
                        "priority": "medium",
                        "duration": 40,
                        "tag": "读书",
                        "color": "#5f79d6",
                        "icon": "menu_book",
                        "note": "已有模板",
                        "createdAt": "2026-05-14T00:00:00.000Z",
                        "updatedAt": "2026-05-14T00:00:00.000Z",
                    }
                ],
                "plans": [],
            }
        },
    )

    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json({"action": "generate", "thread_id": "task-ai-thread-1", "text": "我每天下午三点都要打球半小时"})
        accepted = ws.receive_json()
        assert accepted["type"] == "accepted"
        # generate 阶段会先返回若干 status，再返回 generated。
        generated = None
        for _ in range(6):
            event = ws.receive_json()
            if event.get("type") == "generated":
                generated = event
                break
        assert generated is not None
        assert generated["parsed"]["title"] == "打球"
        assert generated["parsed"]["cycle"] == "daily"
        assert generated["parsed"]["time"] == "15:00"
        assert "template_decision" in generated
        assert isinstance(generated["template_decision"].get("candidates"), list)

        ws.send_json(
            {
                "action": "create",
                "thread_id": "task-ai-thread-1",
                "parsed": generated["parsed"],
                "template_strategy": "new",
                "template_draft": generated["template_draft"],
            }
        )
        accepted_create = ws.receive_json()
        assert accepted_create["type"] == "accepted"
        created = ws.receive_json()
        assert created["type"] == "created"
        assert isinstance(created["task_list"], list)
        assert len(created["task_list"]) >= 1

        task_list = created["task_list"]
        task_list[0]["selected"] = True
        custom_start_date = "2026-12-25"
        custom_time = "21:35"
        task_list[0]["startDate"] = custom_start_date
        task_list[0]["time"] = custom_time
        ws.send_json(
            {
                "action": "confirm",
                "thread_id": "task-ai-thread-1",
                "template_strategy": "new",
                "template_draft": generated["template_draft"],
                "task_list": task_list,
            }
        )
        accepted_confirm = ws.receive_json()
        assert accepted_confirm["type"] == "accepted"
        confirmed = ws.receive_json()
        assert confirmed["type"] == "confirmed"
        assert confirmed["created_template"] is True
        assert len(confirmed["created_plan_ids"]) >= 1
        created_plan_id = confirmed["created_plan_ids"][0]

    saved = client.get("/tasks/state").json()["state"]
    assert len(saved["templates"]) >= 2
    assert len(saved["plans"]) >= 1
    created_plan = next((item for item in saved["plans"] if item["id"] == created_plan_id), None)
    assert created_plan is not None
    assert created_plan["startAt"].startswith(f"{custom_start_date}T{custom_time}")
    assert not created_plan["startAt"].endswith("Z")


def test_tasks_ai_websocket_supports_reopen_after_first_confirm() -> None:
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
    thread_id = "task-ai-thread-reopen"

    # 1) 首次生成
    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json({"action": "generate", "thread_id": thread_id, "text": "我每天下午三点都要打球半小时"})
        assert ws.receive_json()["type"] == "accepted"
        generated = None
        for _ in range(6):
            event = ws.receive_json()
            if event.get("type") == "generated":
                generated = event
                break
        assert generated is not None

    # 2) 新连接继续 create
    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json(
            {
                "action": "create",
                "thread_id": thread_id,
                "parsed": generated["parsed"],
                "template_strategy": "new",
                "template_draft": generated["template_draft"],
            }
        )
        assert ws.receive_json()["type"] == "accepted"
        created = ws.receive_json()
        assert created["type"] == "created"
        task_list = created["task_list"]
        assert task_list

    # 3) 再次新连接 confirm
    task_list[0]["selected"] = True
    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json(
            {
                "action": "confirm",
                "thread_id": thread_id,
                "template_strategy": "new",
                "template_draft": generated["template_draft"],
                "task_list": task_list,
            }
        )
        assert ws.receive_json()["type"] == "accepted"
        confirmed = ws.receive_json()
        assert confirmed["type"] == "confirmed"
        assert confirmed["created_plan_ids"]

    # 4) 完成首轮后重新连接再次 generate，不应报连接失败
    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json({"action": "generate", "thread_id": thread_id, "text": "每周二晚上八点读书一小时"})
        assert ws.receive_json()["type"] == "accepted"
        regenerated = None
        for _ in range(6):
            event = ws.receive_json()
            if event.get("type") == "generated":
                regenerated = event
                break
        assert regenerated is not None
        assert regenerated["parsed"]["title"]


class _SlowTemplateDecisionModel:
    def invoke(self, _prompt: str) -> str:
        sleep(2)
        return '{"need_new_template": false, "decision_reason": "slow llm", "candidates": []}'


class _SlowTemplateDecisionLLM:
    def __init__(self) -> None:
        self.model = _SlowTemplateDecisionModel()


def test_tasks_ai_websocket_generate_falls_back_when_template_decision_times_out(monkeypatch) -> None:
    from app.api import routes as api_routes

    monkeypatch.setattr(api_routes, "TASK_AI_TEMPLATE_DECISION_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(api_routes, "TASK_AI_TEMPLATE_DECISION_PROGRESS_INTERVAL_SECONDS", 1)

    app = create_app(
        service=ReadingService(
            llm=_SlowTemplateDecisionLLM(),
            chat_repository=InMemoryChatRepository(),
            default_user_id="default-user",
        ),
        auth_enabled=False,
    )
    client = TestClient(app)

    with client.websocket_connect("/ws/tasks/ai-create") as ws:
        ws.send_json({"action": "generate", "thread_id": "task-ai-timeout", "text": "我每天下午三点打球半小时"})
        assert ws.receive_json()["type"] == "accepted"

        fallback_status = None
        generated = None
        for _ in range(12):
            event = ws.receive_json()
            if event.get("type") == "status" and event.get("step") == "fallback":
                fallback_status = event
            if event.get("type") == "generated":
                generated = event
                break

    assert fallback_status is not None
    assert "自动切换到规则匹配" in fallback_status.get("message", "")
    assert generated is not None
    assert isinstance(generated.get("template_decision", {}).get("candidates"), list)
