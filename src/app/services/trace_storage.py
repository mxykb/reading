from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from app.config_utils import get_project_config_path, load_project_config
from app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class StoredTrace:
    """Result returned after one rendered trace markdown is persisted."""

    object_name: str
    storage_backend: str
    url: str | None = None


class TraceStorage:
    """Persist one chat trace as a standalone object in local storage or MinIO."""

    def __init__(
        self,
        config: dict | None = None,
        *,
        local_dir: str | Path | None = None,
    ) -> None:
        project_config = config if config is not None else load_project_config(get_project_config_path())
        storage_config = project_config.get("storage", {})
        self.backend = str(storage_config.get("backend") or "local").lower()
        self.minio_config = storage_config.get("minio", {})
        self.object_prefix = str(self.minio_config.get("object_prefix") or "reading-growth").strip("/")

        configured_local_dir = (
            local_dir
            or os.getenv("TRACE_OUTPUT_DIR")
            or os.getenv("TRACE_FILE_PATH")
            or storage_config.get("local_dir")
            or "runtime/storage"
        )
        resolved = Path(configured_local_dir).expanduser().resolve()
        if resolved.suffix:
            # 兼容旧的 TRACE_FILE_PATH=file.md 配置；现在统一落到其父目录下。
            resolved = resolved.parent
        self.local_dir = resolved
        self.local_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            "初始化追踪存储：后端：%s 本地目录：%s 对象前缀：%s",
            self.backend,
            self.local_dir,
            self.object_prefix,
        )

    def build_object_name(
        self,
        *,
        thread_id: str,
        trace_id: str,
        request_id: str | None,
        created_at: datetime,
    ) -> str:
        """Build a migration-friendly object key for one trace markdown file."""
        created_at_utc = created_at.astimezone(timezone.utc)
        safe_thread_id = self._safe_path_part(thread_id) or "default-thread"
        safe_request_id = self._safe_path_part(request_id or "no-request") or "no-request"
        safe_trace_id = self._safe_path_part(trace_id) or "trace"
        timestamp = created_at_utc.strftime("%Y%m%dT%H%M%S.%fZ")
        return (
            f"{self.object_prefix}/traces/"
            f"{safe_thread_id}/"
            f"{created_at_utc:%Y/%m/%d}/"
            f"{timestamp}-{safe_request_id}-{safe_trace_id}.md"
        )

    def save_trace(
        self,
        *,
        thread_id: str,
        trace_id: str,
        request_id: str | None,
        created_at: datetime,
        content: bytes,
    ) -> StoredTrace:
        object_name = self.build_object_name(
            thread_id=thread_id,
            trace_id=trace_id,
            request_id=request_id,
            created_at=created_at,
        )
        if self.backend == "minio":
            return self._save_to_minio(object_name=object_name, content=content)
        return self._save_to_local(object_name=object_name, content=content)

    def _save_to_local(self, *, object_name: str, content: bytes) -> StoredTrace:
        target = self.local_dir / object_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        logger.info("追踪文档保存到本地：%s", target)
        return StoredTrace(
            object_name=object_name,
            storage_backend="local",
            url=str(target),
        )

    def _save_to_minio(self, *, object_name: str, content: bytes) -> StoredTrace:
        try:
            from minio import Minio
        except ImportError as exc:  # pragma: no cover - depends on optional runtime install
            raise RuntimeError("MinIO trace backend requires `minio` package. Please install dependencies first.") from exc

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
            content_type="text/markdown; charset=utf-8",
        )
        public_base_url = self.minio_config.get("public_base_url")
        url = f"{str(public_base_url).rstrip('/')}/{bucket}/{object_name}" if public_base_url else None
        logger.info("追踪文档保存到 MinIO：bucket：%s object：%s", bucket, object_name)
        return StoredTrace(
            object_name=object_name,
            storage_backend="minio",
            url=url,
        )

    @staticmethod
    def _safe_path_part(value: str) -> str:
        normalized = re.sub(r"[^a-zA-Z0-9._-]+", "_", (value or "").strip())
        normalized = normalized.strip("._-")
        return normalized[:80]
