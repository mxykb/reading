from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums import ReadingMode


class KeyConcept(BaseModel):
    """关键概念条目。"""

    term: str = Field(..., description="概念术语")
    explanation: str = Field(..., description="概念解释")


class AnalysisObject(BaseModel):
    """统一分析输出结构，供所有模式复用。"""

    # 当前分析模式。
    mode: ReadingMode
    # 成长卡片标题与摘要（用于沉淀层）。
    card_title: str
    card_summary: str
    # 面向用户展示的整体摘要。
    summary: str
    # 给出本次结论的依据，便于解释和调试。
    reason: str
    # 关键观点与概念。
    core_points: list[str] = Field(default_factory=list)
    key_concepts: list[KeyConcept] = Field(default_factory=list)
    # 关键引文。
    key_quotes: list[str] = Field(default_factory=list)
    # 成长主题、反思问题与微行动。
    growth_themes: list[str] = Field(default_factory=list)
    reflection_questions: list[str] = Field(default_factory=list)
    micro_action: str


class GrowthCard(BaseModel):
    """会话沉淀对象：可持久化的成长卡片。"""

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


class UserArchive(BaseModel):
    """用户级归档对象：把某次会话阶段性沉淀成可迁移 JSON。"""

    id: str
    user_id: str
    source_session_id: str
    source_session_title: str
    book_title: str | None = None
    author: str | None = None
    title: str
    content: str
    session_summary: str
    object_name: str
    storage_backend: str
    url: str | None = None
    created_at: datetime
