from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject, GrowthCard


class ChatRequest(BaseModel):
    thread_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    book_title: str | None = None
    author: str | None = None
    mode: ReadingMode | None = None


class ChatResponse(BaseModel):
    thread_id: str
    mode: ReadingMode | None = None
    analysis_object: AnalysisObject | None = None
    growth_card: GrowthCard | None = None
    response: str


class ThreadMemoryResponse(BaseModel):
    thread_id: str
    memory: list[str]


class ThreadCardsResponse(BaseModel):
    thread_id: str
    cards: list[GrowthCard]


class HealthResponse(BaseModel):
    status: str
