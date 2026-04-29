from __future__ import annotations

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
