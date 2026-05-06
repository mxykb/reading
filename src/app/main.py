from __future__ import annotations

import os
import sys
import asyncio
import inspect
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

# 支持直接运行本文件（例如 IDE 点击运行 src/app/main.py）。
# 直接运行脚本时，默认 sys.path 里不一定包含项目的 `src` 目录，
# 会导致 `from app.xxx import ...` 失败，这里做一次轻量兜底。
if __package__ in {None, ""}:
    src_dir = Path(__file__).resolve().parents[1]
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

from app.api.routes import router
from app.auth import build_admin_auth_settings, build_auth_settings
from app.config_utils import get_project_config_path, load_project_config
from app.persistence.chat_repository import build_chat_repository
from app.persistence.memory_repository import build_structured_memory_repository
from app.services.archive_storage import ArchiveStorage
from app.services.document_storage import DocumentStorage
from app.services.reading_service import ReadingService
from app.services.trace_storage import TraceStorage
from app.utils.logging import configure_logging, get_logger
from app.utils.tracing import SessionTraceWriter

logger = get_logger(__name__)


def create_app(
    service: ReadingService | None = None,
    *,
    auth_enabled: bool | None = None,
    auth_password_hash: str | None = None,
    auth_session_secret: str | None = None,
    admin_password_hash: str | None = None,
    document_storage: DocumentStorage | None = None,
) -> FastAPI:
    load_dotenv()
    configure_logging()

    logger.info("开始创建应用")
    app = FastAPI(title="Reading Growth Assistant", version="0.1.0")

    config_path = get_project_config_path()
    project_config = load_project_config(config_path)
    logger.info("配置加载完成：%s", config_path)
    auth_settings = build_auth_settings(
        project_config.get("auth", {}),
        enabled_override=auth_enabled,
        password_hash_override=auth_password_hash,
        session_secret_override=auth_session_secret,
    )
    logger.info("认证开关：%s", auth_settings.enabled)
    admin_auth_settings = build_admin_auth_settings(
        project_config.get("admin", {}),
        password_hash_override=admin_password_hash,
    )
    logger.info("后台认证开关：%s", admin_auth_settings.enabled)

    app.state.auth_settings = auth_settings
    app.state.admin_auth_settings = admin_auth_settings
    app.state.admin_access_tickets = {}
    structured_memory_repository = build_structured_memory_repository(project_config)
    app.state.reading_service = service or ReadingService(
        chat_repository=build_chat_repository(project_config),
        structured_memory_repo=structured_memory_repository,
        archive_storage=ArchiveStorage(project_config),
        trace_writer=SessionTraceWriter(trace_storage=TraceStorage(project_config)),
    )
    app.state.structured_memory_repository = structured_memory_repository
    app.state.document_storage = document_storage or DocumentStorage(project_config)

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", "") or uuid4().hex[:12]
        request.state.request_id = request_id

        start_time = perf_counter()
        client_host = request.client.host if request.client else "unknown"
        logger.info(
            "收到请求：请求ID：%s 方法：%s 路径：%s 客户端：%s",
            request_id,
            request.method,
            request.url.path,
            client_host,
        )

        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = (perf_counter() - start_time) * 1000
            logger.exception(
                "请求处理异常：请求ID：%s 方法：%s 路径：%s 耗时：%.2fms",
                request_id,
                request.method,
                request.url.path,
                elapsed_ms,
            )
            raise

        elapsed_ms = (perf_counter() - start_time) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "请求处理完成：请求ID：%s 方法：%s 路径：%s 状态：%s 耗时：%.2fms",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    app.add_middleware(
        SessionMiddleware,
        secret_key=auth_settings.session_secret,
        same_site="lax",
        https_only=False,
    )

    app.include_router(router)

    assets_dir = Path(__file__).resolve().parent / "web" / "assets"
    if assets_dir.exists():
        logger.info("挂载静态资源目录：%s", assets_dir)
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    else:
        logger.warning("静态资源目录不存在：%s", assets_dir)

    logger.info("应用创建完成")
    return app


app = create_app()


def run_embedded_server(target_app: FastAPI, *, host: str, port: int) -> None:
    """用于脚本直跑/IDE 调试的服务启动入口。"""
    import uvicorn

    # 部分调试器（如 PyCharm）会补丁 asyncio.run，但签名不带 loop_factory。
    # uvicorn 在新版本会调用 asyncio_run(..., loop_factory=...)，导致 TypeError。
    run_signature = inspect.signature(asyncio.run)
    supports_loop_factory = "loop_factory" in run_signature.parameters

    if supports_loop_factory:
        uvicorn.run(target_app, host=host, port=port, reload=False)
        return

    logger.warning("检测到调试器 asyncio 兼容模式，使用兼容启动路径")
    config = uvicorn.Config(app=target_app, host=host, port=port, reload=False)
    server = uvicorn.Server(config)
    asyncio.run(server.serve())


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8011"))
    logger.info("直接运行 main.py，启动服务：%s:%d", host, port)
    run_embedded_server(app, host=host, port=port)
