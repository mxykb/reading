from datetime import datetime, timezone
from pathlib import Path

from app.config_utils import load_project_config
from app.services.document_storage import DocumentStorage
from app.services.trace_storage import TraceStorage


def test_project_config_contains_mysql_and_minio_connection_settings() -> None:
    config = load_project_config()

    database = config["database"]
    assert database["backend"] == "mysql"
    assert isinstance(database["mysql"]["host"], str)
    assert database["mysql"]["host"]
    assert isinstance(database["mysql"]["port"], int)
    assert database["mysql"]["port"] > 0
    assert database["mysql"]["username"] == "replace-db-user"
    assert database["mysql"]["password"] == "replace-db-password"

    storage = config["storage"]
    assert storage["backend"] == "minio"
    assert storage["minio"]["endpoint"].startswith("http")
    assert storage["minio"]["console_url"].startswith("http")
    assert storage["minio"]["object_prefix"] == "reading-growth"


def test_document_storage_uses_migratable_object_prefix_for_local_backend(tmp_path: Path) -> None:
    storage = DocumentStorage(
        {
            "storage": {
                "backend": "local",
                "local_dir": str(tmp_path),
                "minio": {"object_prefix": "reading-growth"},
            }
        }
    )

    stored = storage.save(
        filename="../论持久战 笔记.txt",
        content=b"notes",
        content_type="text/plain",
    )

    assert stored.object_name.startswith("reading-growth/documents/")
    assert stored.object_name.endswith(".txt")
    assert Path(stored.url or "").exists()


def test_document_storage_can_partition_user_avatars_under_avatar_prefix(tmp_path: Path) -> None:
    storage = DocumentStorage(
        {
            "storage": {
                "backend": "local",
                "local_dir": str(tmp_path),
                "minio": {"object_prefix": "reading-growth"},
            }
        }
    )

    stored = storage.save(
        filename="avatar.png",
        content=b"avatar-bytes",
        content_type="image/png",
        object_kind="avatars",
        owner_id="user_123",
    )

    assert stored.object_name.startswith("reading-growth/avatars/user_123/")
    assert stored.object_name.endswith(".png")
    assert Path(stored.url or "").exists()


def test_trace_storage_uses_thread_and_date_partitioned_object_prefix(tmp_path: Path) -> None:
    storage = TraceStorage(
        {
            "storage": {
                "backend": "local",
                "local_dir": str(tmp_path),
                "minio": {"object_prefix": "reading-growth"},
            }
        }
    )

    created_at = datetime(2026, 5, 5, 8, 9, 10, tzinfo=timezone.utc)
    stored = storage.save_trace(
        thread_id="trace thread / one",
        trace_id="trace123",
        request_id="req-1",
        created_at=created_at,
        content=b"trace payload",
    )

    assert stored.object_name.startswith("reading-growth/traces/trace_thread_one/2026/05/05/")
    assert stored.object_name.endswith("-req-1-trace123.md")
    assert Path(stored.url or "").exists()

