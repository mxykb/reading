from __future__ import annotations

from datetime import datetime
from typing import Literal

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


class LibraryBook(BaseModel):
    """图书馆书架中的一本书。"""

    id: str
    user_id: str
    filename: str
    title: str
    author: str | None = None
    format: Literal["pdf", "epub"]
    object_name: str
    url: str | None = None
    total_pages: int = Field(ge=1)
    supports_font_resize: bool
    # 记录最近一次阅读位置，打开图书时可直接回到对应页。
    current_page: int = Field(default=1, ge=1)
    # 记录阅读器字号缩放，EPUB 分页与该值相关，需与页码一起持久化。
    font_scale: float = Field(default=1.0, ge=0.8, le=1.8)
    created_at: datetime
    updated_at: datetime


class LibraryBookPage(BaseModel):
    """阅读器返回的一页文本内容。"""

    page_number: int = Field(ge=1)
    content: str
    kind: Literal["text"] = "text"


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
    source_segment_id: str
    segment_end_turn_index: int
    archive_kind: Literal["manual"] = "manual"
    created_at: datetime


class MemorySegment(BaseModel):
    """当前线程内的阶段窗口，不允许跨手动归档点。"""

    id: str
    user_id: str
    thread_id: str
    segment_index: int
    start_message_id: str | None = None
    end_message_id: str | None = None
    start_turn_index: int = 1
    end_turn_index: int | None = None
    status: Literal["open", "closed"] = "open"
    closed_by: Literal["manual_archive", "auto_rollover", "system"] | None = None
    created_at: datetime
    closed_at: datetime | None = None


class PhaseMemory(BaseModel):
    """每 20 个完整 turn 生成一次的阶段性记忆。"""

    id: str
    segment_id: str
    thread_id: str
    user_id: str
    batch_no: int
    start_turn_index: int
    end_turn_index: int
    summary: str
    themes: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    source_turn_count: int
    created_at: datetime


class LongTermFact(BaseModel):
    """可跨任务复用的长期事实记忆。"""

    id: str
    user_id: str
    fact_type: Literal["preference", "background", "role", "constraint", "habit", "other"]
    content: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: str
    source_thread_id: str
    source_segment_id: str
    source_turn_index: int
    status: Literal["active", "superseded", "invalidated"] = "active"
    valid_from: datetime
    valid_to: datetime | None = None
    updated_at: datetime


class LongTermFactCandidate(BaseModel):
    """单轮对话中检测出的长期事实候选。"""

    fact_type: Literal["preference", "background", "role", "constraint", "habit", "other"]
    content: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: str


class TurnMemoryEvaluationResult(BaseModel):
    """大模型对单轮对话可沉淀价值的结构化判断。"""

    conversation_quality_score: int = Field(ge=0, le=100)
    quality_reason: str
    is_phase_memory_worthy: bool
    phase_memory_reason: str
    long_term_fact_signal: bool
    long_term_facts: list[LongTermFactCandidate] = Field(default_factory=list)


class TurnMemoryEvaluationRecord(BaseModel):
    """异步落库的单轮记忆评估记录。"""

    id: str
    user_id: str
    thread_id: str
    segment_id: str
    turn_index: int
    user_message_id: str
    assistant_message_id: str
    conversation_quality_score: int = Field(ge=0, le=100)
    quality_reason: str
    is_phase_memory_worthy: bool
    phase_memory_reason: str
    long_term_fact_signal: bool
    created_at: datetime


class PhaseMemorySummaryResult(BaseModel):
    """阶段性记忆总结结果。"""

    summary: str
    themes: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    source_turn_count: int
