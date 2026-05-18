import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.archive_storage import ArchiveStorage
from app.services.document_storage import DocumentStorage
from app.services.reading_service import ReadingService
from tests.auth_helpers import CaptureEmailSender, register_user_via_api


def test_user_settings_can_be_saved_exported_and_account_can_be_deactivated(tmp_path: Path) -> None:
    sender = CaptureEmailSender()
    document_storage = DocumentStorage({"storage": {"backend": "local", "local_dir": str(tmp_path / "storage")}})
    archive_storage = ArchiveStorage({"storage": {"backend": "local", "local_dir": str(tmp_path / "storage")}})
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM(), archive_storage=archive_storage),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
        document_storage=document_storage,
    )
    client = TestClient(app)

    register_user_via_api(client, sender, email="settings@example.com", password="SettingsPass_2026!")

    initial = client.get("/users/settings")
    assert initial.status_code == 200, initial.text
    initial_payload = initial.json()
    assert initial_payload["user"]["email"] == "settings@example.com"
    assert initial_payload["model"]["has_api_key"] is False

    profile_update = client.put(
        "/users/settings/profile",
        json={"display_name": "设置中的读者"},
    )
    assert profile_update.status_code == 200, profile_update.text

    current_user = client.get("/users/current")
    assert current_user.status_code == 200
    assert current_user.json()["user"]["display_name"] == "设置中的读者"
    assert current_user.json()["user"]["email"] == "settings@example.com"

    avatar_upload = client.post(
        "/users/settings/avatar",
        files={"file": ("avatar.png", b"fake-image-bytes", "image/png")},
    )
    assert avatar_upload.status_code == 200, avatar_upload.text
    assert avatar_upload.json()["user"]["avatar_url"]
    assert avatar_upload.json()["user"]["avatar_url"].startswith("/storage/object/")
    assert "reading-growth/avatars/" in avatar_upload.json()["user"]["avatar_url"]

    refreshed_user = client.get("/users/current")
    assert refreshed_user.status_code == 200
    assert refreshed_user.json()["user"]["avatar_url"] == avatar_upload.json()["user"]["avatar_url"]

    avatar_fetch = client.get(avatar_upload.json()["user"]["avatar_url"])
    assert avatar_fetch.status_code == 200, avatar_fetch.text
    assert avatar_fetch.content == b"fake-image-bytes"
    assert avatar_fetch.headers.get("content-type", "").startswith("image/png")

    model_update = client.put(
        "/users/settings/model",
        json={
            "provider": "qwen",
            "model": "qwen-plus",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": "user-own-secret-key",
            "temperature": 0.4,
            "max_tokens": 2048,
        },
    )
    assert model_update.status_code == 200, model_update.text

    preferences_update = client.put(
        "/users/settings/preferences",
        json={
            "language_preference": "zh-CN",
            "theme_preference": "dark",
            "notifications_enabled": False,
            "daily_reminder_enabled": True,
        },
    )
    assert preferences_update.status_code == 200, preferences_update.text

    stored_user = client.get("/users/current").json()["user"]
    repo = client.app.state.reading_service.chat_repository
    stored_settings = repo.get_user_settings(user_id=stored_user["id"])
    assert stored_settings is not None
    assert stored_settings.llm_api_key_encrypted
    assert stored_settings.llm_api_key_encrypted != "user-own-secret-key"

    refreshed = client.get("/users/settings")
    assert refreshed.status_code == 200
    refreshed_payload = refreshed.json()
    assert refreshed_payload["model"]["provider"] == "qwen"
    assert refreshed_payload["model"]["model"] == "qwen-plus"
    assert refreshed_payload["model"]["has_api_key"] is True
    assert "api_key" not in refreshed_payload["model"]
    assert refreshed_payload["preferences"]["theme_preference"] == "dark"
    assert refreshed_payload["preferences"]["notifications_enabled"] is False
    assert refreshed_payload["preferences"]["daily_reminder_enabled"] is True

    export_response = client.get("/users/export")
    assert export_response.status_code == 200, export_response.text
    assert "attachment;" in export_response.headers.get("content-disposition", "")
    export_payload = json.loads(export_response.content.decode("utf-8"))
    assert export_payload["user"]["email"] == "settings@example.com"
    assert export_payload["settings"]["model"]["provider"] == "qwen"

    delete_response = client.delete("/users/account")
    assert delete_response.status_code == 200, delete_response.text

    auth_status = client.get("/auth/status")
    assert auth_status.status_code == 200
    assert auth_status.json()["success"] is False

    unauthorized = client.get("/users/current")
    assert unauthorized.status_code == 401

    bad_login = client.post(
        "/auth/login",
        json={"email": "settings@example.com", "password": "SettingsPass_2026!"},
    )
    assert bad_login.status_code == 401


def test_user_model_settings_are_used_for_subsequent_chat(tmp_path: Path) -> None:
    sender = CaptureEmailSender()
    document_storage = DocumentStorage({"storage": {"backend": "local", "local_dir": str(tmp_path / "storage")}})
    archive_storage = ArchiveStorage({"storage": {"backend": "local", "local_dir": str(tmp_path / "storage")}})
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM(), archive_storage=archive_storage),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
        document_storage=document_storage,
    )
    client = TestClient(app)

    register_user_via_api(client, sender, email="llm-reader@example.com", password="ReaderPass_2026!")

    model_update = client.put(
        "/users/settings/model",
        json={
            "provider": "qwen",
            "model": "qwen-settings-test",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": "settings-test-key",
            "temperature": 0.2,
            "max_tokens": 512,
        },
    )
    assert model_update.status_code == 200, model_update.text

    chat = client.post(
        "/chat",
        json={
            "thread_id": "settings-model-thread",
            "message": "我想继续聊这段阅读笔记。",
            "book_title": "测试之书",
            "author": "测试作者",
            "mode": None,
        },
    )
    assert chat.status_code == 200, chat.text

    messages = client.get("/threads/settings-model-thread/messages")
    assert messages.status_code == 200
    assistant_rows = [item for item in messages.json()["messages"] if item["role"] == "assistant"]
    assert assistant_rows
    assert assistant_rows[-1]["user_id"] == "qwen-settings-test"


def test_legacy_avatar_urls_are_rewritten_to_authenticated_storage_proxy(tmp_path: Path) -> None:
    sender = CaptureEmailSender()
    storage_root = tmp_path / "storage"
    document_storage = DocumentStorage(
        {
            "storage": {
                "backend": "local",
                "local_dir": str(storage_root),
                "minio": {
                    "bucket": "reading-documents",
                    "public_base_url": "http://storage.example.com:9100",
                    "object_prefix": "reading-growth",
                },
            }
        }
    )
    archive_storage = ArchiveStorage({"storage": {"backend": "local", "local_dir": str(storage_root)}})
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM(), archive_storage=archive_storage),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
        document_storage=document_storage,
    )
    client = TestClient(app)

    register_user_via_api(client, sender, email="legacy-avatar@example.com", password="LegacyAvatar_2026!")
    current_user = client.get("/users/current")
    assert current_user.status_code == 200, current_user.text
    user_id = current_user.json()["user"]["id"]

    stored_avatar = document_storage.save(
        filename="legacy-avatar.png",
        content=b"legacy-avatar-bytes",
        content_type="image/png",
        object_kind="avatars",
        owner_id=user_id,
    )
    legacy_public_url = f"http://storage.example.com:9100/reading-documents/{stored_avatar.object_name}"
    repo = client.app.state.reading_service.chat_repository
    repo.update_user_profile(
        user_id=user_id,
        display_name=current_user.json()["user"]["display_name"],
        avatar_url=legacy_public_url,
    )

    refreshed_current = client.get("/users/current")
    assert refreshed_current.status_code == 200, refreshed_current.text
    assert refreshed_current.json()["user"]["avatar_url"].startswith("/storage/object/")
    assert stored_avatar.object_name in refreshed_current.json()["user"]["avatar_url"]

    refreshed_settings = client.get("/users/settings")
    assert refreshed_settings.status_code == 200, refreshed_settings.text
    assert refreshed_settings.json()["user"]["avatar_url"] == refreshed_current.json()["user"]["avatar_url"]

    avatar_fetch = client.get(refreshed_current.json()["user"]["avatar_url"])
    assert avatar_fetch.status_code == 200, avatar_fetch.text
    assert avatar_fetch.content == b"legacy-avatar-bytes"
