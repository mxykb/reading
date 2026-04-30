from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import ValidationError
from starlette.concurrency import iterate_in_threadpool
from starlette.websockets import WebSocketDisconnect

from app.api.schemas import (
    ChatRequest,
    ChatResponse,
    ChatMessageResponse,
    ChatSessionResponse,
    CurrentUserResponse,
    DocumentUploadResponse,
    GenerateCardRequest,
    GenerateCardResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    ThreadListResponse,
    ThreadCardsResponse,
    ThreadMessagesResponse,
    ThreadMemoryResponse,
    UserProfileResponse,
)
from app.auth import AuthSettings, verify_password
from app.services.document_storage import DocumentStorage, StoredDocument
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


def _websocket_client_host(websocket: WebSocket) -> str:
    return websocket.client.host if websocket.client else "unknown"


def _user_response(user) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
    )


def _session_response(session) -> ChatSessionResponse:
    return ChatSessionResponse(
        id=session.id,
        user_id=session.user_id,
        title=session.title,
        book_title=session.book_title,
        author=session.author,
        created_at=session.created_at,
        updated_at=session.updated_at,
        last_message_at=session.last_message_at,
        message_count=session.message_count,
    )


def _message_response(message) -> ChatMessageResponse:
    return ChatMessageResponse(
        id=message.id,
        session_id=message.session_id,
        user_id=message.user_id,
        role=message.role,
        content=message.content,
        created_at=message.created_at,
    )


def get_service(request: Request) -> ReadingService:
    """从 FastAPI app state 中读取 ReadingService 单例。"""
    service: ReadingService | None = getattr(request.app.state, "reading_service", None)
    if service is None:
        logger.error(
            "读取服务实例失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="ReadingService not initialized")
    return service


def get_document_storage(request: Request) -> DocumentStorage:
    """读取文档存储服务。"""
    storage: DocumentStorage | None = getattr(request.app.state, "document_storage", None)
    if storage is None:
        logger.error(
            "读取文档存储失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="DocumentStorage not initialized")
    return storage


def get_auth_settings(request: Request) -> AuthSettings:
    """读取运行时认证配置。"""
    settings: AuthSettings | None = getattr(request.app.state, "auth_settings", None)
    if settings is None:
        logger.error(
            "读取认证配置失败：请求ID：%s 路径：%s",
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
            "认证已关闭，跳过校验：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        return

    if request.session.get("authenticated"):
        logger.debug(
            "认证通过：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        return

    logger.warning(
        "认证失败：请求ID：%s 路径：%s 客户端：%s",
        _request_id(request),
        request.url.path,
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="Unauthorized")


async def _send_websocket_error(
    websocket: WebSocket,
    *,
    status_code: int,
    detail: str,
) -> None:
    await websocket.send_json(
        {
            "type": "error",
            "status": status_code,
            "detail": detail,
        }
    )


@router.get("/", include_in_schema=False)
def home(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """主页：登录后可访问。"""
    if auth.enabled and not request.session.get("authenticated"):
        logger.info(
            "未登录，跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not INDEX_FILE.exists():
        logger.error("主页文件不存在：%s", INDEX_FILE)
        raise HTTPException(status_code=500, detail="index.html not found")

    logger.info(
        "返回主页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(INDEX_FILE)


@router.get("/login", include_in_schema=False)
def login_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """登录页。"""
    if not auth.enabled:
        logger.info("认证已关闭，登录页跳回主页：请求ID：%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if request.session.get("authenticated"):
        logger.info("已登录，登录页跳回主页：请求ID：%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if not LOGIN_FILE.exists():
        logger.error("登录页文件不存在：%s", LOGIN_FILE)
        raise HTTPException(status_code=500, detail="login.html not found")

    logger.info("返回登录页：请求ID：%s", _request_id(request))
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
        logger.info("认证已关闭，直接登录：请求ID：%s", _request_id(request))
        return LoginResponse(success=True, message="Auth disabled")

    if verify_password(payload.password, auth.password_hash):
        request.session["authenticated"] = True
        logger.info(
            "登录成功：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return LoginResponse(success=True, message="登录成功")

    logger.warning(
        "登录失败，密码错误：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="密码错误")


@router.post("/auth/logout", response_model=LoginResponse, include_in_schema=False)
def logout(request: Request) -> LoginResponse:
    """退出登录。"""
    request.session.clear()
    logger.info(
        "退出登录成功：请求ID：%s 客户端：%s",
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
        "读取认证状态：请求ID：%s 已认证：%s",
        _request_id(request),
        authed,
    )
    return LoginResponse(success=authed, message=message)


@router.get("/users/current", response_model=CurrentUserResponse)
def get_current_user(
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> CurrentUserResponse:
    """读取当前业务用户。当前阶段固定为默认用户。"""
    return CurrentUserResponse(user=_user_response(service.get_current_user()))


@router.get("/threads", response_model=ThreadListResponse)
def list_threads(
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadListResponse:
    """列出当前用户的聊天会话，供前端侧边栏切换。"""
    user = service.get_current_user()
    threads = service.list_chat_sessions()
    return ThreadListResponse(
        user=_user_response(user),
        threads=[_session_response(item) for item in threads],
    )


@router.get("/threads/{thread_id}/messages", response_model=ThreadMessagesResponse)
def list_thread_messages(
    thread_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> ThreadMessagesResponse:
    """读取某个会话的聊天消息，AI 消息的 user_id 为模型名称。"""
    messages = service.list_chat_messages(thread_id)
    return ThreadMessagesResponse(
        thread_id=thread_id,
        messages=[_message_response(item) for item in messages],
    )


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
        "收到聊天请求：请求ID：%s 线程：%s 模式提示：%s 消息长度：%d",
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
            "聊天请求处理成功：请求ID：%s 线程：%s 模式：%s 卡片ID：%s",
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
            "聊天请求处理失败：请求ID：%s 线程：%s 错误：%s",
            request_id,
            payload.thread_id,
            exc,
        )
        raise HTTPException(status_code=500, detail=f"chat failed: {exc}") from exc


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    """WebSocket chat endpoint for immediate send feedback and streamed responses."""
    request_id = websocket.headers.get("x-request-id", "") or uuid4().hex[:12]
    await websocket.accept()
    logger.info(
        "WebSocket 连接已建立：请求ID：%s 路径：%s 客户端：%s",
        request_id,
        websocket.url.path,
        _websocket_client_host(websocket),
    )

    auth: AuthSettings | None = getattr(websocket.app.state, "auth_settings", None)
    if auth is None:
        logger.error("WebSocket 认证配置不存在：请求ID：%s", request_id)
        await _send_websocket_error(websocket, status_code=500, detail="Auth settings not initialized")
        await websocket.close(code=1011)
        return

    if auth.enabled and not websocket.session.get("authenticated"):
        logger.warning(
            "WebSocket 认证失败：请求ID：%s 客户端：%s",
            request_id,
            _websocket_client_host(websocket),
        )
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    service: ReadingService | None = getattr(websocket.app.state, "reading_service", None)
    if service is None:
        logger.error("WebSocket 读取服务实例失败：请求ID：%s", request_id)
        await _send_websocket_error(websocket, status_code=500, detail="ReadingService not initialized")
        await websocket.close(code=1011)
        return

    while True:
        try:
            raw_payload = await websocket.receive_json()
        except WebSocketDisconnect:
            logger.info("WebSocket 客户端断开：请求ID：%s", request_id)
            return
        except Exception as exc:
            logger.warning("WebSocket 请求体解析失败：请求ID：%s 错误：%s", request_id, exc)
            await _send_websocket_error(websocket, status_code=400, detail="Invalid JSON payload")
            continue

        try:
            payload = ChatRequest.model_validate(raw_payload)
        except ValidationError as exc:
            logger.warning("WebSocket 请求参数错误：请求ID：%s 错误：%s", request_id, exc)
            await _send_websocket_error(websocket, status_code=422, detail="Invalid chat payload")
            continue

        logger.info(
            "收到 WebSocket 聊天请求：请求ID：%s 线程：%s 模式提示：%s 消息长度：%d",
            request_id,
            payload.thread_id,
            payload.mode.value if payload.mode else None,
            len(payload.message),
        )
        await websocket.send_json({"type": "accepted", "thread_id": payload.thread_id})

        response_parts: list[str] = []
        try:
            stream = service.stream_chat(
                thread_id=payload.thread_id,
                message=payload.message,
                book_title=payload.book_title,
                author=payload.author,
                mode=payload.mode.value if payload.mode else None,
                request_id=request_id,
            )
            async for chunk in iterate_in_threadpool(stream):
                response_parts.append(chunk)
                await websocket.send_json({"type": "chunk", "content": chunk})

            response = "".join(response_parts)
            await websocket.send_json(
                {
                    "type": "done",
                    "thread_id": payload.thread_id,
                    "mode": None,
                    "analysis_object": None,
                    "growth_card": None,
                    "response": response,
                }
            )
            logger.info(
                "WebSocket 聊天请求处理成功：请求ID：%s 线程：%s 回复长度：%d",
                request_id,
                payload.thread_id,
                len(response),
            )
        except WebSocketDisconnect:
            logger.info("WebSocket 客户端处理中断开：请求ID：%s 线程：%s", request_id, payload.thread_id)
            return
        except Exception as exc:
            logger.exception(
                "WebSocket 聊天请求处理失败：请求ID：%s 线程：%s 错误：%s",
                request_id,
                payload.thread_id,
                exc,
            )
            await _send_websocket_error(websocket, status_code=500, detail=f"chat failed: {exc}")


@router.post("/threads/{thread_id}/cards/generate", response_model=GenerateCardResponse)
def generate_card(
    thread_id: str,
    payload: GenerateCardRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_auth),
) -> GenerateCardResponse:
    """把上次归档后的会话内容总结为一张成长卡片。"""
    request_id = _request_id(request)
    try:
        result = service.generate_growth_card(
            thread_id=thread_id,
            book_title=payload.book_title,
            author=payload.author,
            mode=payload.mode.value if payload.mode else None,
            request_id=request_id,
        )
        return GenerateCardResponse(
            thread_id=result.thread_id,
            mode=result.mode,
            analysis_object=result.analysis_object,
            growth_card=result.growth_card,
            response=result.response,
        )
    except Exception as exc:
        logger.exception(
            "成长卡片生成失败：请求ID：%s 线程：%s 错误：%s",
            request_id,
            thread_id,
            exc,
        )
        raise HTTPException(status_code=500, detail=f"generate card failed: {exc}") from exc


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    storage: DocumentStorage = Depends(get_document_storage),
    _: None = Depends(require_auth),
) -> DocumentUploadResponse:
    """上传阅读文档，当前支持本地存储或 MinIO。"""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="empty file")

    stored: StoredDocument = storage.save(
        filename=file.filename or "uploaded-document",
        content=content,
        content_type=file.content_type,
    )
    logger.info(
        "文档上传完成：请求ID：%s 文件：%s 存储：%s",
        _request_id(request),
        stored.filename,
        stored.storage_backend,
    )
    return DocumentUploadResponse(
        filename=stored.filename,
        object_name=stored.object_name,
        storage_backend=stored.storage_backend,
        url=stored.url,
    )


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
        "读取会话记忆成功：请求ID：%s 线程：%s 数量：%d",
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
        "读取成长卡片成功：请求ID：%s 线程：%s 数量：%d",
        _request_id(request),
        thread_id,
        len(cards),
    )
    return ThreadCardsResponse(thread_id=thread_id, cards=cards)


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """健康检查接口。"""
    logger.debug("健康检查：请求ID：%s", _request_id(request))
    return HealthResponse(status="ok")


