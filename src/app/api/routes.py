from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from app.api.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    ThreadCardsResponse,
    ThreadMemoryResponse,
)
from app.auth import AuthSettings, verify_password
from app.services.reading_service import ReadingService
from app.utils.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
INDEX_FILE = WEB_DIR / "index.html"
LOGIN_FILE = WEB_DIR / "login.html"


def get_service(request: Request) -> ReadingService:
    """从 FastAPI app state 中读取 ReadingService 单例。"""
    service: ReadingService | None = getattr(request.app.state, "reading_service", None)
    if service is None:
        raise HTTPException(status_code=500, detail="ReadingService not initialized")
    return service


def get_auth_settings(request: Request) -> AuthSettings:
    """读取运行时认证配置。"""
    settings: AuthSettings | None = getattr(request.app.state, "auth_settings", None)
    if settings is None:
        raise HTTPException(status_code=500, detail="Auth settings not initialized")
    return settings


def require_auth(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> None:
    """受保护接口认证依赖。"""
    if not auth.enabled:
        return

    if request.session.get("authenticated"):
        return

    raise HTTPException(status_code=401, detail="Unauthorized")


@router.get("/", include_in_schema=False)
def home(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """主页：登录后可访问。"""
    if auth.enabled and not request.session.get("authenticated"):
        return RedirectResponse(url="/login", status_code=303)

    if not INDEX_FILE.exists():
        raise HTTPException(status_code=500, detail="index.html not found")

    return FileResponse(INDEX_FILE)


@router.get("/login", include_in_schema=False)
def login_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """登录页。"""
    if not auth.enabled:
        return RedirectResponse(url="/", status_code=303)

    if request.session.get("authenticated"):
        return RedirectResponse(url="/", status_code=303)

    if not LOGIN_FILE.exists():
        raise HTTPException(status_code=500, detail="login.html not found")

    return FileResponse(LOGIN_FILE)


@router.post("/auth/login", response_model=LoginResponse, include_in_schema=False)
def login(
    payload: LoginRequest,
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> LoginResponse:
    """密码登录：验证成功后写入会话。"""
    if not auth.enabled:
        request.session["authenticated"] = True
        return LoginResponse(success=True, message="Auth disabled")

    if verify_password(payload.password, auth.password_hash):
        request.session["authenticated"] = True
        return LoginResponse(success=True, message="登录成功")

    raise HTTPException(status_code=401, detail="密码错误")


@router.post("/auth/logout", response_model=LoginResponse, include_in_schema=False)
def logout(request: Request) -> LoginResponse:
    """退出登录。"""
    request.session.clear()
    return LoginResponse(success=True, message="已退出登录")


@router.get("/auth/status", response_model=LoginResponse, include_in_schema=False)
def auth_status(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> LoginResponse:
    """查询当前会话认证状态。"""
    authed = (not auth.enabled) or bool(request.session.get("authenticated"))
    message = "已登录" if authed else "未登录"
    return LoginResponse(success=authed, message=message)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ChatResponse:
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
def get_memory(
    thread_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadMemoryResponse:
    """读取会话记忆摘要。"""
    memory = service.get_thread_memory(thread_id)
    return ThreadMemoryResponse(thread_id=thread_id, memory=memory)


@router.get("/threads/{thread_id}/cards", response_model=ThreadCardsResponse)
def get_cards(
    thread_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadCardsResponse:
    """读取会话沉淀的成长卡片。"""
    cards = service.get_thread_cards(thread_id)
    return ThreadCardsResponse(thread_id=thread_id, cards=cards)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """健康检查接口。"""
    return HealthResponse(status="ok")
