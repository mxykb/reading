from __future__ import annotations

from pathlib import Path
from time import perf_counter
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes import router
from app.auth import build_auth_settings
from app.config_utils import get_project_config_path, load_project_config
from app.services.reading_service import ReadingService
from app.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)


def create_app(
    service: ReadingService | None = None,
    *,
    auth_enabled: bool | None = None,
    auth_password_hash: str | None = None,
    auth_session_secret: str | None = None,
) -> FastAPI:
    load_dotenv()
    configure_logging()

    logger.info("app.create.start")
    app = FastAPI(title="Reading Growth Assistant", version="0.1.0")

    config_path = get_project_config_path()
    project_config = load_project_config(config_path)
    logger.info("app.config.loaded path=%s", config_path)
    auth_settings = build_auth_settings(
        project_config.get("auth", {}),
        enabled_override=auth_enabled,
        password_hash_override=auth_password_hash,
        session_secret_override=auth_session_secret,
    )
    logger.info("app.auth.config enabled=%s", auth_settings.enabled)

    app.state.auth_settings = auth_settings
    app.state.reading_service = service or ReadingService()

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", "") or uuid4().hex[:12]
        request.state.request_id = request_id

        start_time = perf_counter()
        client_host = request.client.host if request.client else "unknown"
        logger.info(
            "request.start request_id=%s method=%s path=%s client=%s",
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
                "request.error request_id=%s method=%s path=%s elapsed_ms=%.2f",
                request_id,
                request.method,
                request.url.path,
                elapsed_ms,
            )
            raise

        elapsed_ms = (perf_counter() - start_time) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request.end request_id=%s method=%s path=%s status=%s elapsed_ms=%.2f",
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
        logger.info("app.assets.mount path=%s", assets_dir)
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    else:
        logger.warning("app.assets.missing path=%s", assets_dir)

    logger.info("app.create.done")
    return app


app = create_app()
