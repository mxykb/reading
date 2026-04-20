from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI

from app.api.routes import router
from app.services.reading_service import ReadingService


def create_app(service: ReadingService | None = None) -> FastAPI:
    load_dotenv()
    app = FastAPI(title="Reading Growth Assistant", version="0.1.0")
    app.state.reading_service = service or ReadingService()
    app.include_router(router)
    return app


app = create_app()
