from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject, GrowthCard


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


class DocumentUploadResponse(BaseModel):
    """文档上传响应体。"""

    filename: str
    object_name: str
    storage_backend: str
    url: str | None = None


class ThreadMemoryResponse(BaseModel):
    """`GET /threads/{thread_id}/memory` 响应体。"""

    thread_id: str
    memory: list[str]


class ThreadCardsResponse(BaseModel):
    """`GET /threads/{thread_id}/cards` 响应体。"""

    thread_id: str
    cards: list[GrowthCard]


class UserProfileResponse(BaseModel):
    """当前默认用户。"""

    id: str
    username: str
    display_name: str


class CurrentUserResponse(BaseModel):
    """当前登录上下文绑定的业务用户。"""

    user: UserProfileResponse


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


class ThreadMessagesResponse(BaseModel):
    """会话聊天内容回放。"""

    thread_id: str
    messages: list[ChatMessageResponse]


class HealthResponse(BaseModel):
    """`GET /health` 响应体。"""

    status: str


class LoginRequest(BaseModel):
    """`POST /auth/login` 请求体。"""

    password: str = Field(..., min_length=1)


class LoginResponse(BaseModel):
    """`POST /auth/login` 响应体。"""

    success: bool
    message: str
