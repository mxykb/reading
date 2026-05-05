from __future__ import annotations

import json
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from app.config_utils import get_project_config_path, load_project_config
from app.domain.models import UserArchive
from app.utils.logging import get_logger

logger = get_logger(__name__)


class ArchiveStorage:
    """User archive storage facade with local and MinIO backends."""

    def __init__(self, config: dict | None = None) -> None:
        project_config = config if config is not None else load_project_config(get_project_config_path())
        storage_config = project_config.get("storage", {})
        self.backend = str(storage_config.get("backend") or "local").lower()
        # 归档和上传共用统一本地根目录，方便后续整批迁移到 MinIO。
        self.local_dir = Path(storage_config.get("local_dir") or "runtime/storage").resolve()
        self.minio_config = storage_config.get("minio", {})
        self.object_prefix = str(self.minio_config.get("object_prefix") or "reading-growth").strip("/")
        self.local_dir.mkdir(parents=True, exist_ok=True)
        logger.info("初始化归档存储：后端：%s 本地目录：%s", self.backend, self.local_dir)

    def build_object_name(self, *, user_id: str, archive_id: str, created_at: datetime) -> str:
        """Build a stable, migration-friendly object key for one user archive."""
        safe_user_id = self._safe_path_part(user_id) or "unknown-user"
        return (
            f"{self.object_prefix}/archives/"
            f"{safe_user_id}/"
            f"{created_at:%Y/%m/%d}/"
            f"{archive_id}.json"
        )

    def save_archive(self, archive: UserArchive) -> UserArchive:
        """Persist archive JSON and return the same model with storage metadata filled."""
        payload = archive.model_dump(mode="json")
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        if self.backend == "minio":
            return self._save_to_minio(archive=archive, content=content)
        return self._save_to_local(archive=archive, content=content)

    def list_archives(self, *, user_id: str) -> list[UserArchive]:
        """Read all persisted archive JSON files for one user, newest first."""
        if self.backend == "minio":
            rows = self._list_from_minio(user_id=user_id)
        else:
            rows = self._list_from_local(user_id=user_id)
        return sorted(rows, key=lambda item: item.created_at, reverse=True)

    def _save_to_local(self, *, archive: UserArchive, content: bytes) -> UserArchive:
        target = self.local_dir / archive.object_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        logger.info("归档保存到本地：%s", target)
        return archive.model_copy(update={"storage_backend": "local", "url": str(target)})

    def _save_to_minio(self, *, archive: UserArchive, content: bytes) -> UserArchive:
        client, bucket, public_base_url = self._minio_client()
        client.put_object(
            bucket,
            archive.object_name,
            BytesIO(content),
            length=len(content),
            content_type="application/json; charset=utf-8",
        )
        url = f"{str(public_base_url).rstrip('/')}/{bucket}/{archive.object_name}" if public_base_url else None
        logger.info("归档保存到 MinIO：bucket：%s object：%s", bucket, archive.object_name)
        return archive.model_copy(update={"storage_backend": "minio", "url": url})

    def _list_from_local(self, *, user_id: str) -> list[UserArchive]:
        safe_user_id = self._safe_path_part(user_id) or "unknown-user"
        base = self.local_dir / self.object_prefix / "archives" / safe_user_id
        if not base.exists():
            return []
        archives: list[UserArchive] = []
        for file_path in base.rglob("*.json"):
            try:
                archives.append(UserArchive.model_validate_json(file_path.read_text(encoding="utf-8")))
            except Exception as exc:
                logger.warning("跳过不可解析归档文件：%s 错误：%s", file_path, exc)
        return archives

    def _list_from_minio(self, *, user_id: str) -> list[UserArchive]:
        client, bucket, _ = self._minio_client()
        safe_user_id = self._safe_path_part(user_id) or "unknown-user"
        prefix = f"{self.object_prefix}/archives/{safe_user_id}/"
        archives: list[UserArchive] = []
        for item in client.list_objects(bucket, prefix=prefix, recursive=True):
            if not item.object_name or not item.object_name.endswith(".json"):
                continue
            try:
                response = client.get_object(bucket, item.object_name)
                try:
                    archives.append(UserArchive.model_validate_json(response.read().decode("utf-8")))
                finally:
                    response.close()
                    response.release_conn()
            except Exception as exc:
                logger.warning("跳过不可解析 MinIO 归档：%s 错误：%s", item.object_name, exc)
        return archives

    def _minio_client(self):
        try:
            from minio import Minio
        except ImportError as exc:  # pragma: no cover - depends on optional runtime install
            raise RuntimeError("MinIO archive backend requires `minio` package. Please install dependencies first.") from exc

        raw_endpoint = str(self.minio_config.get("endpoint") or "")
        access_key = self.minio_config.get("access_key")
        secret_key = self.minio_config.get("secret_key")
        bucket = self.minio_config.get("bucket")
        parsed_endpoint = urlparse(raw_endpoint)
        endpoint = parsed_endpoint.netloc if parsed_endpoint.scheme else raw_endpoint
        secure = parsed_endpoint.scheme == "https" if parsed_endpoint.scheme else bool(self.minio_config.get("secure", False))
        if not all([endpoint, access_key, secret_key, bucket]):
            raise RuntimeError("MinIO config requires endpoint/access_key/secret_key/bucket.")

        client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
        return client, bucket, self.minio_config.get("public_base_url")

    @staticmethod
    def _safe_path_part(value: str) -> str:
        return "-".join(Path(value).name.replace("\\", "-").replace("/", "-").split())
