from __future__ import annotations

from datetime import datetime

from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.enums import ReadingMode
from app.domain.models import (
    AnalysisObject,
    GrowthCard,
    LibraryBook,
    LibraryBookPage,
    LongTermFact,
    MemorySegment,
    PhaseMemory,
    TurnMemoryEvaluationRecord,
    UserArchive,
)


class ChatRequest(BaseModel):
    """`POST /chat` 请求体。"""

    # 会话线程 ID：同一 thread_id 可复用历史记忆。
    thread_id: str = Field(..., min_length=1)
    # 用户本轮输入，可以是摘抄、章节文本或追问。
    message: str = Field(..., min_length=1)
    book_title: str | None = None
    author: str | None = None
    # 可选显式模式；为空时由系统自动识别。
    mode: ReadingMode | None = None


class ChatResponse(BaseModel):
    """`POST /chat` 响应体。"""

    thread_id: str
    mode: ReadingMode | None = None
    analysis_object: AnalysisObject | None = None
    growth_card: GrowthCard | None = None
    archive: UserArchive | None = None
    # 前端直接展示的 markdown 文本。
    response: str


class GenerateCardRequest(BaseModel):
    """`POST /threads/{thread_id}/cards/generate` 请求体。"""

    book_title: str | None = None
    author: str | None = None
    mode: ReadingMode | None = None


class GenerateCardResponse(BaseModel):
    """生成并归档成长卡片的响应体。"""

    thread_id: str
    mode: ReadingMode | None = None
    analysis_object: AnalysisObject | None = None
    growth_card: GrowthCard | None = None
    response: str


class ArchiveCurrentThreadRequest(BaseModel):
    """`POST /threads/{thread_id}/archive` 请求体。"""

    book_title: str | None = None
    author: str | None = None


class ArchiveResponse(BaseModel):
    """单条用户归档响应。"""

    archive: UserArchive


class ArchiveListResponse(BaseModel):
    """当前用户的全部归档列表。"""

    archives: list[UserArchive]


class DeleteThreadResponse(BaseModel):
    """会话假删除响应。"""

    success: bool
    thread_id: str


class DocumentUploadResponse(BaseModel):
    """文档上传响应体。"""

    filename: str
    object_name: str
    storage_backend: str
    url: str | None = None


class LibraryBookListResponse(BaseModel):
    """当前用户书架列表。"""

    books: list[LibraryBook]


class LibraryBookPagesResponse(BaseModel):
    """窗口化按页读取结果。"""

    book: LibraryBook
    current_page: int
    total_pages: int
    start_page: int
    end_page: int
    pages: list[LibraryBookPage]


class LibraryBookReadingStateUpdateRequest(BaseModel):
    """更新阅读进度与字号。"""

    current_page: int = Field(..., ge=1)
    font_scale: float = Field(default=1.0)


class DeleteLibraryBookResponse(BaseModel):
    """从书架移除图书。"""

    success: bool
    book_id: str


class BatchDeleteLibraryBooksRequest(BaseModel):
    """批量移除书架图书请求。"""

    book_ids: list[str] = Field(default_factory=list, min_length=1)

    @field_validator("book_ids")
    @classmethod
    def validate_book_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized: list[str] = []
        for item in value:
            book_id = str(item or "").strip()
            if not book_id or book_id in seen:
                continue
            seen.add(book_id)
            normalized.append(book_id)
        if not normalized:
            raise ValueError("book_ids must not be empty")
        return normalized


class DeleteLibraryBooksResponse(BaseModel):
    """批量移除书架图书响应。"""

    success: bool
    deleted_book_ids: list[str] = Field(default_factory=list)
    missing_book_ids: list[str] = Field(default_factory=list)


class TaskCenterStateResponse(BaseModel):
    state: dict[str, Any]
    updated_at: datetime | None = None


class TaskCenterStateUpdateRequest(BaseModel):
    state: dict[str, Any]


class DailyRecordStateResponse(BaseModel):
    state: dict[str, Any]
    updated_at: datetime | None = None


class DailyRecordStateUpdateRequest(BaseModel):
    state: dict[str, Any]


class DailyRecordInsightRequest(BaseModel):
    date: str = Field(..., min_length=8, max_length=16)
    status: dict[str, str] = Field(default_factory=dict)
    journal: dict[str, str] = Field(default_factory=dict)
    review: dict[str, str] = Field(default_factory=dict)


class DailyRecordInsightWebsocketRequest(DailyRecordInsightRequest):
    action: str = Field(default="generate", min_length=1, max_length=24)


class DailyRecordInsightResponse(BaseModel):
    insight: str
    prompt_version: str
    generated_at: datetime


class TaskTagOptionsResponse(BaseModel):
    tags: list[str]


class TaskAiParseRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)


class TaskAiParsedFieldsResponse(BaseModel):
    title: str
    tag: str
    kind: str = "task"
    cycle: str
    time: str | None = None
    duration: int | None = None
    priority: str
    startDate: str
    note: str = ""
    missingFields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TaskAiTemplateMatchResponse(BaseModel):
    matched: bool
    templateId: str = ""
    templateTitle: str = ""
    score: float = 0.0
    reason: str = ""


class TaskAiTemplateDraftResponse(BaseModel):
    title: str
    tag: str
    duration: int
    priority: str
    icon: str
    note: str = ""
    color: str


class TaskAiPlanDraftResponse(BaseModel):
    title: str
    startDate: str
    time: str | None = None
    kind: str = "task"
    cycle: str
    duration: int
    priority: str
    tag: str
    icon: str
    color: str
    note: str = ""
    templateId: str = ""


class TaskAiParseResponse(BaseModel):
    parsed: TaskAiParsedFieldsResponse
    template_match: TaskAiTemplateMatchResponse
    template_draft: TaskAiTemplateDraftResponse
    plan_draft: TaskAiPlanDraftResponse


class TaskAiTemplateCandidateResponse(BaseModel):
    template_id: str
    template_title: str
    match_score: float
    reason: str


class TaskAiTemplateDecisionResponse(BaseModel):
    need_new_template: bool
    decision_reason: str
    candidates: list[TaskAiTemplateCandidateResponse] = Field(default_factory=list)


class TaskAiTaskDraftResponse(BaseModel):
    id: str
    selected: bool = True
    title: str
    startDate: str
    time: str | None = None
    kind: str = "task"
    cycle: str
    duration: int
    priority: str
    tag: str
    icon: str
    color: str
    note: str = ""
    templateId: str = ""


class TaskAiWebsocketRequest(BaseModel):
    action: str = Field(..., min_length=1)
    thread_id: str = Field(..., min_length=1, max_length=80)
    text: str | None = Field(default=None, max_length=500)
    parsed: dict[str, Any] | None = None
    template_strategy: str | None = None
    selected_template_id: str | None = None
    template_draft: dict[str, Any] | None = None
    task_list: list[dict[str, Any]] | None = None


class ThreadMemoryResponse(BaseModel):
    """`GET /threads/{thread_id}/memory` 响应体。"""

    thread_id: str
    memory: list[str]


class ThreadCardsResponse(BaseModel):
    """`GET /threads/{thread_id}/cards` 响应体。"""

    thread_id: str
    cards: list[GrowthCard]


class UserProfileResponse(BaseModel):
    """当前登录上下文绑定的业务用户。"""

    id: str
    username: str
    display_name: str
    avatar_url: str | None = None


class CurrentUserProfileResponse(UserProfileResponse):
    """右上角用户面板和会话上下文所需的精简账号信息。"""

    email: str | None = None


class SettingsUserProfileResponse(BaseModel):
    """设置页需要的用户资料。"""

    id: str
    email: str
    display_name: str
    avatar_url: str | None = None


class CurrentUserResponse(BaseModel):
    """当前登录上下文绑定的业务用户。"""

    user: CurrentUserProfileResponse


class LLMProviderOptionResponse(BaseModel):
    value: str
    label: str
    default_model: str | None = None
    default_base_url: str | None = None
    default_temperature: float | None = None
    default_max_tokens: int | None = None


class UserSettingsModelResponse(BaseModel):
    provider: str | None = None
    model: str | None = None
    base_url: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    has_api_key: bool = False


class UserSettingsPreferencesResponse(BaseModel):
    language_preference: str
    theme_preference: str
    notifications_enabled: bool
    daily_reminder_enabled: bool


class UserSettingsPrivacyResponse(BaseModel):
    storage_backend: str
    api_key_storage: str


class UserSettingsResponse(BaseModel):
    user: SettingsUserProfileResponse
    model: UserSettingsModelResponse
    preferences: UserSettingsPreferencesResponse
    privacy: UserSettingsPrivacyResponse
    provider_options: list[LLMProviderOptionResponse]


class UpdateUserProfileRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=64)


class UpdateUserModelSettingsRequest(BaseModel):
    provider: str = Field(..., min_length=1)
    model: str = Field(..., min_length=1)
    base_url: str | None = None
    api_key: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=65536)


class UpdateUserPreferencesRequest(BaseModel):
    language_preference: str = Field(..., min_length=2, max_length=32)
    theme_preference: str = Field(..., min_length=3, max_length=16)
    notifications_enabled: bool
    daily_reminder_enabled: bool


class ChatSessionResponse(BaseModel):
    """侧边栏会话摘要。"""

    id: str
    user_id: str
    title: str
    book_title: str | None = None
    author: str | None = None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None
    message_count: int


class ThreadListResponse(BaseModel):
    """当前用户的聊天会话列表。"""

    user: UserProfileResponse
    threads: list[ChatSessionResponse]


class ChatMessageResponse(BaseModel):
    """一条聊天消息。AI 消息的 user_id 记录模型名称。"""

    id: str
    session_id: str
    user_id: str
    role: str
    content: str
    created_at: datetime


class AdminUserSummaryResponse(BaseModel):
    """后台用户统计摘要。"""

    id: str
    username: str
    display_name: str
    session_count: int
    message_count: int
    turn_count: int
    total_tokens: int
    avg_duration_ms: int
    last_message_at: datetime | None = None


class AdminUserListResponse(BaseModel):
    """后台用户列表。"""

    users: list[AdminUserSummaryResponse]


class AdminSessionSummaryResponse(BaseModel):
    """后台会话统计摘要。"""

    id: str
    user_id: str
    title: str
    book_title: str | None = None
    author: str | None = None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None
    message_count: int
    turn_count: int
    total_tokens: int
    avg_duration_ms: int


class AdminSessionListResponse(BaseModel):
    """某个用户的后台会话列表。"""

    user_id: str
    sessions: list[AdminSessionSummaryResponse]


class AdminChatTurnResponse(BaseModel):
    """后台展示的一轮用户/AI 对话及其观测数据。"""

    session_id: str
    turn_index: int
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse | None = None
    mode: ReadingMode | None = None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    duration_ms: int
    created_at: datetime


class AdminSessionTurnsResponse(BaseModel):
    """某个会话的逐轮统计明细。"""

    session_id: str
    turns: list[AdminChatTurnResponse]


class AdminUserLongTermFactsResponse(BaseModel):
    """后台查看某个用户的长期事实记忆。"""

    user_id: str
    facts: list[LongTermFact]


class AdminSessionMemoryRecordsResponse(BaseModel):
    """后台查看某个会话的结构化记忆明细。"""

    session_id: str
    segments: list[MemorySegment]
    phase_memories: list[PhaseMemory]
    turn_memory_evaluations: list[TurnMemoryEvaluationRecord]


class ThreadMessagesResponse(BaseModel):
    """会话聊天内容回放。"""

    thread_id: str
    messages: list[ChatMessageResponse]


class HealthResponse(BaseModel):
    """`GET /health` 响应体。"""

    status: str


class LoginRequest(BaseModel):
    """`POST /auth/login` 请求体。"""

    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class PasswordOnlyLoginRequest(BaseModel):
    password: str = Field(..., min_length=1)


class SendVerificationCodeRequest(BaseModel):
    email: str = Field(..., min_length=3)

    @field_validator("email")
    @classmethod
    def normalize_send_code_email(cls, value: str) -> str:
        return value.strip().lower()


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3)
    code: str = Field(..., min_length=4, max_length=12)
    password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)

    @field_validator("email")
    @classmethod
    def normalize_register_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("code")
    @classmethod
    def normalize_register_code(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def ensure_passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("两次输入的密码不一致")
        return self


class LoginResponse(BaseModel):
    """`POST /auth/login` 响应体。"""

    success: bool
    message: str


class AdminTicketRequest(BaseModel):
    """WebSocket 暗门返回的后台短期票据。"""

    token: str = Field(..., min_length=1)
