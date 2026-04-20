from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    ThreadCardsResponse,
    ThreadMemoryResponse,
)
from app.services.reading_service import ReadingService
from app.utils.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


def get_service(request: Request) -> ReadingService:
    """从 FastAPI app state 中读取 ReadingService 单例。"""
    service: ReadingService | None = getattr(request.app.state, "reading_service", None)
    if service is None:
        raise HTTPException(status_code=500, detail="ReadingService not initialized")
    return service


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, service: ReadingService = Depends(get_service)) -> ChatResponse:
    """主对话接口：调用图流程并返回结构化结果 + markdown。"""
    try:
        # 关键步骤：把请求参数原样下传到业务层，由业务层驱动 LangGraph。
        result = service.chat(
            thread_id=payload.thread_id,
            message=payload.message,
            book_title=payload.book_title,
            author=payload.author,
            mode=payload.mode.value if payload.mode else None,
        )
        return ChatResponse(
            thread_id=result.thread_id,
            mode=result.mode,
            analysis_object=result.analysis_object,
            growth_card=result.growth_card,
            response=result.response,
        )
    except Exception as exc:
        logger.exception("/chat failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"chat failed: {exc}") from exc


@router.get("/threads/{thread_id}/memory", response_model=ThreadMemoryResponse)
def get_memory(thread_id: str, service: ReadingService = Depends(get_service)) -> ThreadMemoryResponse:
    """读取会话记忆摘要。"""
    memory = service.get_thread_memory(thread_id)
    return ThreadMemoryResponse(thread_id=thread_id, memory=memory)


@router.get("/threads/{thread_id}/cards", response_model=ThreadCardsResponse)
def get_cards(thread_id: str, service: ReadingService = Depends(get_service)) -> ThreadCardsResponse:
    """读取会话沉淀的成长卡片。"""
    cards = service.get_thread_cards(thread_id)
    return ThreadCardsResponse(thread_id=thread_id, cards=cards)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """健康检查接口。"""
    return HealthResponse(status="ok")
