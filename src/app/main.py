from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.services.reading_service import ReadingService


def create_app(service: ReadingService | None = None) -> FastAPI:
    load_dotenv()
    app = FastAPI(title="Reading Growth Assistant", version="0.1.0")
    app.state.reading_service = service or ReadingService()
    app.include_router(router)

    web_dir = Path(__file__).resolve().parent / "web"
    if web_dir.exists():
        # Mount static frontend at root while keeping API routes available.
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return app


app = create_app()
