from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums import ReadingMode


class KeyConcept(BaseModel):
    term: str = Field(..., description="概念术语")
    explanation: str = Field(..., description="概念解释")


class AnalysisObject(BaseModel):
    mode: ReadingMode
    card_title: str
    card_summary: str
    summary: str
    core_points: list[str] = Field(default_factory=list)
    key_concepts: list[KeyConcept] = Field(default_factory=list)
    key_quotes: list[str] = Field(default_factory=list)
    growth_themes: list[str] = Field(default_factory=list)
    reflection_questions: list[str] = Field(default_factory=list)
    micro_action: str


class GrowthCard(BaseModel):
    id: str
    thread_id: str
    mode: ReadingMode
    book_title: str | None = None
    author: str | None = None
    title: str
    summary: str
    core_points: list[str] = Field(default_factory=list)
    growth_themes: list[str] = Field(default_factory=list)
    reflection_questions: list[str] = Field(default_factory=list)
    micro_action: str
    created_at: datetime
