from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes import router
from app.auth import build_auth_settings
from app.config_utils import load_project_config
from app.services.reading_service import ReadingService


def create_app(
    service: ReadingService | None = None,
    *,
    auth_enabled: bool | None = None,
    auth_password_hash: str | None = None,
    auth_session_secret: str | None = None,
) -> FastAPI:
    load_dotenv()
    app = FastAPI(title="Reading Growth Assistant", version="0.1.0")

    project_config = load_project_config()
    auth_settings = build_auth_settings(
        project_config.get("auth", {}),
        enabled_override=auth_enabled,
        password_hash_override=auth_password_hash,
        session_secret_override=auth_session_secret,
    )

    app.state.auth_settings = auth_settings
    app.state.reading_service = service or ReadingService()

    app.add_middleware(
        SessionMiddleware,
        secret_key=auth_settings.session_secret,
        same_site="lax",
        https_only=False,
    )

    app.include_router(router)

    assets_dir = Path(__file__).resolve().parent / "web" / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    return app


app = create_app()
