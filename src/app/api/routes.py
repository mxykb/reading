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


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "na"))


def _client_host(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def get_service(request: Request) -> ReadingService:
    """从 FastAPI app state 中读取 ReadingService 单例。"""
    service: ReadingService | None = getattr(request.app.state, "reading_service", None)
    if service is None:
        logger.error(
            "api.get_service.missing request_id=%s path=%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="ReadingService not initialized")
    return service


def get_auth_settings(request: Request) -> AuthSettings:
    """读取运行时认证配置。"""
    settings: AuthSettings | None = getattr(request.app.state, "auth_settings", None)
    if settings is None:
        logger.error(
            "api.get_auth_settings.missing request_id=%s path=%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="Auth settings not initialized")
    return settings


def require_auth(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> None:
    """受保护接口认证依赖。"""
    if not auth.enabled:
        logger.debug(
            "api.auth.skipped request_id=%s path=%s",
            _request_id(request),
            request.url.path,
        )
        return

    if request.session.get("authenticated"):
        logger.debug(
            "api.auth.passed request_id=%s path=%s",
            _request_id(request),
            request.url.path,
        )
        return

    logger.warning(
        "api.auth.rejected request_id=%s path=%s client=%s",
        _request_id(request),
        request.url.path,
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="Unauthorized")


@router.get("/", include_in_schema=False)
def home(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """主页：登录后可访问。"""
    if auth.enabled and not request.session.get("authenticated"):
        logger.info(
            "api.home.redirect_login request_id=%s client=%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not INDEX_FILE.exists():
        logger.error("api.home.index_missing path=%s", INDEX_FILE)
        raise HTTPException(status_code=500, detail="index.html not found")

    logger.info(
        "api.home.render request_id=%s client=%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(INDEX_FILE)


@router.get("/login", include_in_schema=False)
def login_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """登录页。"""
    if not auth.enabled:
        logger.info("api.login_page.auth_disabled request_id=%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if request.session.get("authenticated"):
        logger.info("api.login_page.already_authed request_id=%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if not LOGIN_FILE.exists():
        logger.error("api.login_page.file_missing path=%s", LOGIN_FILE)
        raise HTTPException(status_code=500, detail="login.html not found")

    logger.info("api.login_page.render request_id=%s", _request_id(request))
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
        logger.info("api.login.bypass request_id=%s", _request_id(request))
        return LoginResponse(success=True, message="Auth disabled")

    if verify_password(payload.password, auth.password_hash):
        request.session["authenticated"] = True
        logger.info(
            "api.login.success request_id=%s client=%s",
            _request_id(request),
            _client_host(request),
        )
        return LoginResponse(success=True, message="登录成功")

    logger.warning(
        "api.login.failed request_id=%s client=%s",
        _request_id(request),
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="密码错误")


@router.post("/auth/logout", response_model=LoginResponse, include_in_schema=False)
def logout(request: Request) -> LoginResponse:
    """退出登录。"""
    request.session.clear()
    logger.info(
        "api.logout.success request_id=%s client=%s",
        _request_id(request),
        _client_host(request),
    )
    return LoginResponse(success=True, message="已退出登录")


@router.get("/auth/status", response_model=LoginResponse, include_in_schema=False)
def auth_status(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> LoginResponse:
    """查询当前会话认证状态。"""
    authed = (not auth.enabled) or bool(request.session.get("authenticated"))
    message = "已登录" if authed else "未登录"
    logger.debug(
        "api.auth_status request_id=%s authed=%s",
        _request_id(request),
        authed,
    )
    return LoginResponse(success=authed, message=message)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ChatResponse:
    """主对话接口：调用图流程并返回结构化结果 + markdown。"""
    request_id = _request_id(request)
    logger.info(
        "api.chat.start request_id=%s thread_id=%s mode_hint=%s message_len=%d",
        request_id,
        payload.thread_id,
        payload.mode.value if payload.mode else None,
        len(payload.message),
    )
    try:
        result = service.chat(
            thread_id=payload.thread_id,
            message=payload.message,
            book_title=payload.book_title,
            author=payload.author,
            mode=payload.mode.value if payload.mode else None,
            request_id=request_id,
        )
        logger.info(
            "api.chat.success request_id=%s thread_id=%s mode=%s card_id=%s",
            request_id,
            payload.thread_id,
            result.mode.value if result.mode else None,
            result.growth_card.id if result.growth_card else None,
        )
        return ChatResponse(
            thread_id=result.thread_id,
            mode=result.mode,
            analysis_object=result.analysis_object,
            growth_card=result.growth_card,
            response=result.response,
        )
    except Exception as exc:
        logger.exception(
            "api.chat.failed request_id=%s thread_id=%s error=%s",
            request_id,
            payload.thread_id,
            exc,
        )
        raise HTTPException(status_code=500, detail=f"chat failed: {exc}") from exc


@router.get("/threads/{thread_id}/memory", response_model=ThreadMemoryResponse)
def get_memory(
    thread_id: str,
    request: Request,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadMemoryResponse:
    """读取会话记忆摘要。"""
    memory = service.get_thread_memory(thread_id)
    logger.info(
        "api.memory.success request_id=%s thread_id=%s count=%d",
        _request_id(request),
        thread_id,
        len(memory),
    )
    return ThreadMemoryResponse(thread_id=thread_id, memory=memory)


@router.get("/threads/{thread_id}/cards", response_model=ThreadCardsResponse)
def get_cards(
    thread_id: str,
    request: Request,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadCardsResponse:
    """读取会话沉淀的成长卡片。"""
    cards = service.get_thread_cards(thread_id)
    logger.info(
        "api.cards.success request_id=%s thread_id=%s count=%d",
        _request_id(request),
        thread_id,
        len(cards),
    )
    return ThreadCardsResponse(thread_id=thread_id, cards=cards)


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """健康检查接口。"""
    logger.debug("api.health request_id=%s", _request_id(request))
    return HealthResponse(status="ok")
