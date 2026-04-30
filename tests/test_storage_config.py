from pathlib import Path

from app.config_utils import load_project_config
from app.services.document_storage import DocumentStorage


def test_project_config_contains_mysql_and_minio_connection_settings() -> None:
    config = load_project_config()

    database = config["database"]
    assert database["backend"] == "mysql"
    assert database["mysql"]["host"] == "101.43.92.199"
    assert database["mysql"]["port"] == 3307
    assert database["mysql"]["username"] == "root"
    assert database["mysql"]["password"] == "Root_2026_Test!"

    storage = config["storage"]
    assert storage["backend"] == "minio"
    assert storage["minio"]["endpoint"] == "http://101.43.92.199:9100"
    assert storage["minio"]["console_url"] == "http://101.43.92.199:9101"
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

