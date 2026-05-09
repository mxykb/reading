from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from app.config_utils import get_project_config_path, load_project_config
from app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class StoredDocument:
    """Result returned after a document is saved."""

    filename: str
    object_name: str
    storage_backend: str
    url: str | None = None


class DocumentStorage:
    """Document storage facade with local and MinIO backends."""

    def __init__(self, config: dict | None = None) -> None:
        project_config = config if config is not None else load_project_config(get_project_config_path())
        storage_config = project_config.get("storage", {})
        self.backend = str(storage_config.get("backend") or "local").lower()
        # 本地回退目录也保持和 MinIO 对象路径同构，避免不同环境下生成物目录结构漂移。
        self.local_dir = Path(storage_config.get("local_dir") or "runtime/storage").resolve()
        self.minio_config = storage_config.get("minio", {})
        self.object_prefix = str(self.minio_config.get("object_prefix") or "reading-growth").strip("/")
        self.local_dir.mkdir(parents=True, exist_ok=True)
        logger.info("初始化文档存储：后端：%s 本地目录：%s", self.backend, self.local_dir)

    def save(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str | None = None,
        object_kind: str = "documents",
        owner_id: str | None = None,
    ) -> StoredDocument:
        object_name = self._build_object_name(
            filename,
            object_kind=object_kind,
            owner_id=owner_id,
        )
        if self.backend == "minio":
            return self._save_to_minio(
                filename=filename,
                object_name=object_name,
                content=content,
                content_type=content_type,
            )
        return self._save_to_local(filename=filename, object_name=object_name, content=content)

    def _build_object_name(
        self,
        filename: str,
        *,
        object_kind: str = "documents",
        owner_id: str | None = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        safe_kind = Path(object_kind or "documents").name.strip().replace("\\", "-").replace("/", "-") or "documents"
        safe_owner = (
            Path(owner_id).name.strip().replace("\\", "_").replace("/", "_").replace(" ", "_")
            if owner_id
            else ""
        )
        safe_name = Path(filename).name.strip().replace("\\", "-").replace("/", "-")
        safe_name = "-".join(safe_name.split()) or "uploaded-document"
        owner_prefix = f"{safe_owner}/" if safe_owner else ""
        return (
            f"{self.object_prefix}/{safe_kind}/"
            f"{owner_prefix}"
            f"{now:%Y/%m/%d}/"
            f"{uuid4().hex}-{safe_name}"
        )

    def _save_to_local(self, *, filename: str, object_name: str, content: bytes) -> StoredDocument:
        target = self.local_dir / object_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        logger.info("文档保存到本地：%s", target)
        return StoredDocument(
            filename=filename,
            object_name=object_name,
            storage_backend="local",
            url=str(target),
        )

    def _save_to_minio(
        self,
        *,
        filename: str,
        object_name: str,
        content: bytes,
        content_type: str | None,
    ) -> StoredDocument:
        try:
            from io import BytesIO

            from minio import Minio
        except ImportError as exc:  # pragma: no cover - depends on optional runtime install
            raise RuntimeError("MinIO backend requires `minio` package. Please install dependencies first.") from exc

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

        client.put_object(
            bucket,
            object_name,
            BytesIO(content),
            length=len(content),
            content_type=content_type or "application/octet-stream",
        )
        public_base_url = self.minio_config.get("public_base_url")
        url = f"{str(public_base_url).rstrip('/')}/{bucket}/{object_name}" if public_base_url else None
        logger.info("文档保存到 MinIO：bucket：%s object：%s", bucket, object_name)
        return StoredDocument(
            filename=filename,
            object_name=object_name,
            storage_backend="minio",
            url=url,
        )
