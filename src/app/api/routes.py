from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from time import time
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError
from starlette.concurrency import iterate_in_threadpool
from starlette.websockets import WebSocketDisconnect

from app.api.schemas import (
    AdminChatTurnResponse,
    AdminSessionMemoryRecordsResponse,
    AdminSessionListResponse,
    AdminSessionSummaryResponse,
    AdminSessionTurnsResponse,
    AdminTicketRequest,
    AdminUserLongTermFactsResponse,
    AdminUserListResponse,
    AdminUserSummaryResponse,
    ArchiveCurrentThreadRequest,
    ArchiveListResponse,
    ArchiveResponse,
    ChatRequest,
    ChatResponse,
    ChatMessageResponse,
    ChatSessionResponse,
    CurrentUserResponse,
    BatchDeleteLibraryBooksRequest,
    CurrentUserProfileResponse,
    DailyRecordStateResponse,
    DailyRecordStateUpdateRequest,
    DailyRecordInsightRequest,
    DailyRecordInsightWebsocketRequest,
    DailyRecordInsightResponse,
    DeleteLibraryBookResponse,
    DeleteLibraryBooksResponse,
    DeleteThreadResponse,
    DocumentUploadResponse,
    GenerateCardRequest,
    GenerateCardResponse,
    HealthResponse,
    LibraryBookListResponse,
    LibraryBookPagesResponse,
    LibraryBookReadingStateUpdateRequest,
    LoginRequest,
    LoginResponse,
    PasswordOnlyLoginRequest,
    RegisterRequest,
    SendVerificationCodeRequest,
    TaskCenterStateResponse,
    TaskCenterStateUpdateRequest,
    TaskAiParseRequest,
    TaskAiParseResponse,
    TaskAiWebsocketRequest,
    TaskTagOptionsResponse,
    ThreadCardsResponse,
    ThreadListResponse,
    ThreadMessagesResponse,
    ThreadMemoryResponse,
    UpdateUserModelSettingsRequest,
    UpdateUserPreferencesRequest,
    UpdateUserProfileRequest,
    UserProfileResponse,
    UserSettingsResponse,
)
from app.auth import AdminAuthSettings, AuthSettings, verify_password
from app.domain.models import LibraryBook
from app.persistence.chat_repository import UserRecord
from app.services.document_storage import DocumentStorage, StoredDocument
from app.services.email_sender import VerificationEmailSender
from app.services.help_manual import render_user_manual_html, resolve_help_asset_path
from app.services.library_service import LibraryBookNotFoundError, LibraryService
from app.services.reading_service import ReadingService
from app.services.task_ai_planner import (
    TaskAiConversationMemory,
    build_task_ai_draft,
    build_task_plan_list,
    decide_template_strategy_with_llm,
)
from app.services.user_auth_service import UserAuthService
from app.services.user_settings_service import UserSettingsService
from app.services.verification_codes import VerificationCodeError, VerificationRateLimitError
from app.utils.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
INDEX_FILE = WEB_DIR / "index.html"
ARCHIVE_FILE = WEB_DIR / "archive.html"
SETTINGS_FILE = WEB_DIR / "settings.html"
LIBRARY_FILE = WEB_DIR / "library.html"
TASKS_FILE = WEB_DIR / "tasks.html"
DAILY_RECORD_FILE = WEB_DIR / "daily-record.html"
LOGIN_FILE = WEB_DIR / "login.html"
ADMIN_FILE = WEB_DIR / "admin.html"
FAVICON_PNG_FILE = WEB_DIR / "assets" / "favicon.png"
ADMIN_GATE_TRIGGER = "我要进入后台"
ADMIN_GATE_PENDING_KEY = "admin_gate_pending"
ADMIN_TICKET_TTL_SECONDS = 300
ADMIN_GATE_TTL_SECONDS = 300
AUTH_SESSION_KEY = "authenticated"
AUTH_USER_ID_SESSION_KEY = "authenticated_user_id"
TASK_TAG_OPTIONS = [
    "读书",
    "精读",
    "泛读",
    "写作",
    "复盘",
    "总结",
    "思考",
    "笔记",
    "摘录",
    "背诵",
    "练字",
    "学习",
    "课程",
    "考试",
    "项目",
    "工作",
    "会议",
    "沟通",
    "计划",
    "整理",
    "收纳",
    "家务",
    "做饭",
    "采购",
    "财务",
    "记账",
    "理财",
    "运动",
    "跑步",
    "散步",
    "骑行",
    "力量训练",
    "拉伸",
    "瑜伽",
    "冥想",
    "呼吸训练",
    "休息",
    "午休",
    "睡眠",
    "早起",
    "早睡",
    "健康",
    "体检",
    "饮食",
    "喝水",
    "社交",
    "亲子",
    "家庭",
    "旅行",
    "兴趣",
    "音乐",
    "绘画",
    "摄影",
    "园艺",
    "清洁",
    "断舍离",
    "灵感",
    "创作",
    "自我成长",
    "情绪管理",
]
TASK_AI_WS_ACTIONS = {"generate", "create", "confirm"}
TASK_AI_MEMORY_TTL_SECONDS = 60 * 60 * 3
TASK_AI_TEMPLATE_DECISION_TIMEOUT_SECONDS = 75
TASK_AI_TEMPLATE_DECISION_PROGRESS_INTERVAL_SECONDS = 8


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
        avatar_url=getattr(user, "avatar_url", None),
    )


def _current_user_response(payload: dict) -> CurrentUserResponse:
    return CurrentUserResponse(user=CurrentUserProfileResponse.model_validate(payload))


def _settings_response(payload: dict) -> UserSettingsResponse:
    return UserSettingsResponse.model_validate(payload)


def _normalize_task_center_state(raw_state: Any) -> dict[str, Any]:
    if not isinstance(raw_state, dict):
        return {}

    allowed_top_level = {
        "view",
        "todaySort",
        "calendarDrawerSort",
        "planKindFilter",
        "selectedDate",
        "calendarYear",
        "calendarMonth",
        "templates",
        "plans",
        "selectedPlanIds",
        "planSelectionMode",
    }
    state = {key: raw_state.get(key) for key in allowed_top_level if key in raw_state}
    templates = state.get("templates")
    plans = state.get("plans")
    selected_plan_ids = state.get("selectedPlanIds")
    if not isinstance(templates, list):
        state["templates"] = []
    if not isinstance(plans, list):
        state["plans"] = []
    if not isinstance(selected_plan_ids, list):
        state["selectedPlanIds"] = []
    return state


def _normalize_daily_record_state(raw_state: Any) -> dict[str, Any]:
    if not isinstance(raw_state, dict):
        return {}
    state: dict[str, Any] = {}
    if "dailyRecordDate" in raw_state:
        state["dailyRecordDate"] = _safe_daily_record_text(raw_state.get("dailyRecordDate"))
    records = raw_state.get("dailyRecords")
    state["dailyRecords"] = records if isinstance(records, dict) else {}
    return state


def _task_ai_memory_store(app) -> dict[str, TaskAiConversationMemory]:
    store = getattr(app.state, "task_ai_memories", None)
    if isinstance(store, dict):
        return store
    store = {}
    app.state.task_ai_memories = store
    return store


def _task_ai_memory_key(*, user_id: str, thread_id: str) -> str:
    return f"{user_id}::{thread_id}"


def _cleanup_task_ai_memories(app) -> None:
    store = _task_ai_memory_store(app)
    now = datetime.now(timezone.utc)
    expired_keys = []
    for key, value in store.items():
        if not isinstance(value, TaskAiConversationMemory):
            expired_keys.append(key)
            continue
        age = (now - value.updated_at).total_seconds()
        if age > TASK_AI_MEMORY_TTL_SECONDS:
            expired_keys.append(key)
    for key in expired_keys:
        store.pop(key, None)


def _normalize_template_candidates(decision: dict[str, Any]) -> list[dict[str, Any]]:
    rows = decision.get("candidates") if isinstance(decision, dict) else []
    if not isinstance(rows, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        template_id = str(item.get("template_id") or "").strip()
        title = str(item.get("template_title") or "").strip()
        if not template_id or not title:
            continue
        try:
            score = float(item.get("match_score"))
        except (TypeError, ValueError):
            score = 0.0
        normalized.append(
            {
                "template_id": template_id,
                "template_title": title,
                "match_score": round(max(0.0, min(1.0, score)), 3),
                "reason": str(item.get("reason") or ""),
            }
        )
    return normalized[:5]


def _safe_daily_record_text(value: Any, fallback: str = "") -> str:
    text = str(value or "").strip()
    return text or fallback


def _build_daily_record_insight_prompt(payload: DailyRecordInsightRequest) -> str:
    normalized_payload = {
        "date": _safe_daily_record_text(payload.date),
        "status": {key: _safe_daily_record_text(value) for key, value in (payload.status or {}).items()},
        "journal": {key: _safe_daily_record_text(value) for key, value in (payload.journal or {}).items()},
        "review": {key: _safe_daily_record_text(value) for key, value in (payload.review or {}).items()},
    }
    return (
        "你是一位温和、克制、长期陪伴型的成长教练，具备心理咨询训练背景，但你不是医疗诊断工具。\n"
        "请基于用户的每日记录写一段 220-420 字的中文「AI 见解」。\n"
        "写作目标：帮助用户被理解、看到情绪线索、获得可执行的支持。\n\n"
        "写作要求：\n"
        "1. 语气温和，不评判，不说教，不夸大。\n"
        "2. 可以做心理学视角的解释，但不要使用医疗诊断结论。\n"
        "3. 结构分为四小段：\n"
        "   - 你今天状态的温柔总结\n"
        "   - 可能的情绪线索与触发关系\n"
        "   - 一个可马上执行的小建议（10 分钟内可开始）\n"
        "   - 一句鼓励收尾\n"
        "4. 不要使用 Markdown，不要编号，不要输出 JSON。\n"
        "5. 最后补充一句最贴合的名人名言。\n\n"
        f"用户记录（JSON）：{json.dumps(normalized_payload, ensure_ascii=False)}"
    )


def _build_daily_record_insight_fallback(payload: DailyRecordInsightRequest) -> str:
    mood = _safe_daily_record_text((payload.status or {}).get("mood"), "有些复杂")
    energy = _safe_daily_record_text((payload.status or {}).get("energy"), "波动中")
    focus = _safe_daily_record_text((payload.status or {}).get("focus"), "起伏")
    completion = _safe_daily_record_text((payload.status or {}).get("completion"), "还在积累")
    summary = _safe_daily_record_text((payload.status or {}).get("summary"))
    happened = _safe_daily_record_text((payload.journal or {}).get("happened"))
    thoughts = _safe_daily_record_text((payload.journal or {}).get("thoughts"))

    opening = (
        f"今天你的整体状态更像是在「{mood}」与「继续前进」之间寻找平衡。"
        f"从精力（{energy}）、专注（{focus}）和完成感（{completion}）看，你并没有停下来，而是在努力稳住节奏。"
    )
    if summary:
        opening += f"你写下的“{summary}”很重要，它已经在帮你给今天定下真实的注脚。"

    clues = "如果把今天放慢来看，情绪起伏往往不是突然发生的，而是由事件、身体状态和自我期待叠加出来的。"
    if happened:
        clues += f"你记录的事情是：{happened}。"
    if thoughts:
        clues += f"你脑海里的感受是：{thoughts}。"

    action = "可以先做一个 10 分钟的小动作：停下手头事情，做 2 分钟深呼吸，再用 8 分钟写下“我此刻最在意的一件事 + 下一步最小动作”。"

    closing = "你已经在认真照看自己了。成长并不要求你每天都完美，只需要你今天比昨天更诚实一点、更温柔一点。"
    mood_context = f"{mood} {energy} {focus} {summary} {thoughts}".strip()
    # 兜底时根据情绪语义给出更贴合的名言，确保输出风格与主提示词保持一致。
    if any(keyword in mood_context for keyword in ["焦虑", "紧张", "不安", "压力"]):
        quote = "最后送你一句：\"我们无法改变风向，但可以调整风帆。\"——亚里士多德"
    elif any(keyword in mood_context for keyword in ["疲惫", "低落", "失落", "沮丧"]):
        quote = "最后送你一句：\"真正的英雄主义，是在看清生活的真相后依然热爱生活。\"——罗曼·罗兰"
    else:
        quote = "最后送你一句：\"道阻且长，行则将至。\"——《荀子》"
    return "\n\n".join([opening, clues, action, closing, quote])


def _chunk_text_for_websocket(text: str, *, chunk_size: int = 120) -> list[str]:
    normalized = str(text or "")
    if not normalized:
        return []
    if chunk_size <= 0:
        return [normalized]
    return [normalized[index : index + chunk_size] for index in range(0, len(normalized), chunk_size)]


def _generate_daily_record_insight_content(
    *,
    payload: DailyRecordInsightRequest,
    request_id: str,
    user_id: str,
    service: ReadingService,
) -> str:
    prompt = _build_daily_record_insight_prompt(payload)
    insight = ""
    llm = (
        service.user_settings_service.resolve_llm_for_user(user_id=user_id, fallback_llm=service.llm)
        if service.user_settings_service
        else service.llm
    )
    model = getattr(llm, "model", None)
    invoke = getattr(model, "invoke", None) if model is not None else None
    if callable(invoke):
        try:
            raw_result = invoke(prompt)
            insight = str(getattr(raw_result, "content", raw_result)).strip()
        except Exception as exc:  # pragma: no cover - fallback behavior tested by API contract assertions.
            logger.warning("每日记录 AI 见解模型调用失败，回退本地生成：请求ID：%s 用户：%s 错误：%s", request_id, user_id, exc)
    if not insight:
        insight = _build_daily_record_insight_fallback(payload)
    return insight


def _normalize_ai_template_draft(raw: Any, *, fallback: dict[str, Any]) -> dict[str, Any]:
    payload = raw if isinstance(raw, dict) else {}
    title = str(payload.get("title") or fallback.get("title") or "待命名模板").strip()
    tag = str(payload.get("tag") or fallback.get("tag") or "未分类").strip() or "未分类"
    duration_raw = payload.get("duration", fallback.get("duration", 30))
    try:
        duration = max(5, int(duration_raw))
    except (TypeError, ValueError):
        duration = 30
    priority = str(payload.get("priority") or fallback.get("priority") or "medium").strip().lower()
    if priority not in {"high", "medium", "low"}:
        priority = "medium"
    icon = str(payload.get("icon") or fallback.get("icon") or "menu_book").strip() or "menu_book"
    note = str(payload.get("note") or fallback.get("note") or "").strip()
    color = str(payload.get("color") or fallback.get("color") or "#5f79d6").strip() or "#5f79d6"
    return {
        "title": title,
        "tag": tag,
        "duration": duration,
        "priority": priority,
        "icon": icon,
        "note": note,
        "color": color,
    }


def _normalize_ai_task_list(raw: Any) -> list[dict[str, Any]]:
    rows = raw if isinstance(raw, list) else []
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(rows):
        if not isinstance(item, dict):
            continue
        selected = bool(item.get("selected", True))
        title = str(item.get("title") or "").strip()
        start_date = str(item.get("startDate") or "").strip()
        start_time = str(item.get("time") or "").strip()
        kind = str(item.get("kind") or "task").strip().lower()
        if kind not in {"task", "goal"}:
            kind = "task"
        cycle = str(item.get("cycle") or "once").strip().lower()
        if cycle not in {"once", "daily", "weekly", "monthly"}:
            cycle = "once"
        priority = str(item.get("priority") or "medium").strip().lower()
        if priority not in {"high", "medium", "low"}:
            priority = "medium"
        tag = str(item.get("tag") or "未分类").strip() or "未分类"
        icon = str(item.get("icon") or "menu_book").strip() or "menu_book"
        color = str(item.get("color") or "#5f79d6").strip() or "#5f79d6"
        note = str(item.get("note") or "").strip()
        template_id = str(item.get("templateId") or "").strip()
        if kind == "goal":
            duration = 0
        else:
            try:
                duration = max(5, int(item.get("duration")))
            except (TypeError, ValueError):
                duration = 30
        if not title or not start_date or not start_time:
            continue
        normalized.append(
            {
                "id": str(item.get("id") or f"draft-{idx + 1}"),
                "selected": selected,
                "title": title,
                "startDate": start_date,
                "time": start_time,
                "kind": kind,
                "cycle": cycle,
                "duration": duration,
                "priority": priority,
                "tag": tag,
                "icon": icon,
                "color": color,
                "note": note,
                "templateId": template_id,
            }
        )
    return normalized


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


def _archive_response(archive):
    return archive


def _admin_user_summary_response(summary) -> AdminUserSummaryResponse:
    return AdminUserSummaryResponse(
        id=summary.id,
        username=summary.username,
        display_name=summary.display_name,
        session_count=summary.session_count,
        message_count=summary.message_count,
        turn_count=summary.turn_count,
        total_tokens=summary.total_tokens,
        avg_duration_ms=summary.avg_duration_ms,
        last_message_at=summary.last_message_at,
    )


def _admin_session_summary_response(session) -> AdminSessionSummaryResponse:
    return AdminSessionSummaryResponse(
        id=session.id,
        user_id=session.user_id,
        title=session.title,
        book_title=session.book_title,
        author=session.author,
        created_at=session.created_at,
        updated_at=session.updated_at,
        last_message_at=session.last_message_at,
        message_count=session.message_count,
        turn_count=session.turn_count,
        total_tokens=session.total_tokens,
        avg_duration_ms=session.avg_duration_ms,
    )


def _admin_turn_response(turn) -> AdminChatTurnResponse:
    return AdminChatTurnResponse(
        session_id=turn.session_id,
        turn_index=turn.turn_index,
        user_message=_message_response(turn.user_message),
        assistant_message=_message_response(turn.assistant_message) if turn.assistant_message else None,
        mode=turn.mode,
        prompt_tokens=turn.prompt_tokens,
        completion_tokens=turn.completion_tokens,
        total_tokens=turn.total_tokens,
        duration_ms=turn.duration_ms,
        created_at=turn.created_at,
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


def get_admin_auth_settings(request: Request) -> AdminAuthSettings:
    """读取隐藏后台认证配置。"""
    settings: AdminAuthSettings | None = getattr(request.app.state, "admin_auth_settings", None)
    if settings is None:
        logger.error(
            "读取后台认证配置失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="Admin auth settings not initialized")
    return settings


def get_user_auth_service(request: Request) -> UserAuthService:
    service: UserAuthService | None = getattr(request.app.state, "user_auth_service", None)
    if service is None:
        logger.error(
            "读取用户认证服务失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="User auth service not initialized")
    return service


def get_verification_email_sender(request: Request) -> VerificationEmailSender:
    sender: VerificationEmailSender | None = getattr(request.app.state, "verification_email_sender", None)
    if sender is None:
        logger.error(
            "读取验证码邮件发送器失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="Verification email sender not initialized")
    return sender


def get_user_settings_service(request: Request) -> UserSettingsService:
    service: UserSettingsService | None = getattr(request.app.state, "user_settings_service", None)
    if service is None:
        logger.error(
            "读取用户设置服务失败：请求ID：%s 路径：%s",
            _request_id(request),
            request.url.path,
        )
        raise HTTPException(status_code=500, detail="User settings service not initialized")
    return service


def get_library_service(
    request: Request,
    storage: DocumentStorage = Depends(get_document_storage),
) -> LibraryService:
    service: LibraryService | None = getattr(request.app.state, "library_service", None)
    if service is None:
        service = LibraryService(document_storage=storage)
        request.app.state.library_service = service
    return service


def _session_is_authenticated(session: dict) -> bool:
    return bool(session.get(AUTH_SESSION_KEY) and session.get(AUTH_USER_ID_SESSION_KEY))


def _login_user_session(request: Request, user: UserRecord) -> None:
    request.session[AUTH_SESSION_KEY] = True
    request.session[AUTH_USER_ID_SESSION_KEY] = user.id


def _resolve_authenticated_user(
    *,
    session: dict,
    auth: AuthSettings,
    auth_service: UserAuthService,
    fallback_user: Callable[[], UserRecord],
) -> UserRecord | None:
    if not auth.enabled:
        return fallback_user()

    if not _session_is_authenticated(session):
        return None

    user_id = str(session.get(AUTH_USER_ID_SESSION_KEY) or "").strip()
    if not user_id:
        return None

    return auth_service.get_user_by_id(user_id)


def require_current_user(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
    auth_service: UserAuthService = Depends(get_user_auth_service),
    service: ReadingService = Depends(get_service),
) -> UserRecord:
    user = _resolve_authenticated_user(
        session=request.session,
        auth=auth,
        auth_service=auth_service,
        fallback_user=service.get_current_user,
    )
    if user is not None:
        return user

    logger.warning(
        "认证失败：请求ID：%s 路径：%s 客户端：%s",
        _request_id(request),
        request.url.path,
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="Unauthorized")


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

    if _session_is_authenticated(request.session):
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


def require_admin_auth(
    request: Request,
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
) -> None:
    """隐藏后台接口认证依赖。普通登录不会通过这里。"""
    if not admin_auth.enabled:
        raise HTTPException(status_code=404, detail="Admin disabled")

    if request.session.get(admin_auth.session_key):
        return

    logger.warning(
        "后台认证失败：请求ID：%s 路径：%s 客户端：%s",
        _request_id(request),
        request.url.path,
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="Admin unauthorized")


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


def _admin_ticket_store(app) -> dict[str, float]:
    store: dict[str, float] | None = getattr(app.state, "admin_access_tickets", None)
    if store is None:
        store = {}
        app.state.admin_access_tickets = store
    now = time()
    expired = [token for token, expires_at in store.items() if expires_at <= now]
    for token in expired:
        store.pop(token, None)
    return store


def _admin_gate_store(app) -> dict[str, float]:
    store: dict[str, float] | None = getattr(app.state, "admin_gate_pending_sessions", None)
    if store is None:
        store = {}
        app.state.admin_gate_pending_sessions = store
    now = time()
    expired = [key for key, expires_at in store.items() if expires_at <= now]
    for key in expired:
        store.pop(key, None)
    return store


def _mark_admin_gate_pending(app, key: str) -> None:
    _admin_gate_store(app)[key] = time() + ADMIN_GATE_TTL_SECONDS


def _is_admin_gate_pending(app, key: str) -> bool:
    return key in _admin_gate_store(app)


def _clear_admin_gate_pending(app, key: str) -> None:
    _admin_gate_store(app).pop(key, None)


def _issue_admin_ticket(app) -> str:
    token = token_urlsafe(24)
    _admin_ticket_store(app)[token] = time() + ADMIN_TICKET_TTL_SECONDS
    return token


def _consume_admin_ticket(app, token: str) -> bool:
    store = _admin_ticket_store(app)
    expires_at = store.pop(token, None)
    return bool(expires_at and expires_at > time())


def _handle_admin_gate_message(
    *,
    session: dict,
    thread_id: str,
    message: str,
    admin_auth: AdminAuthSettings,
    ticket_issuer: Callable[[], str] | None = None,
    is_gate_pending: Callable[[], bool] | None = None,
    mark_gate_pending: Callable[[], None] | None = None,
    clear_gate_pending: Callable[[], None] | None = None,
) -> ChatResponse | None:
    normalized = (message or "").strip()
    if normalized == ADMIN_GATE_TRIGGER:
        session[ADMIN_GATE_PENDING_KEY] = True
        if mark_gate_pending is not None:
            mark_gate_pending()
        return ChatResponse(
            thread_id=thread_id,
            mode=None,
            analysis_object=None,
            growth_card=None,
            archive=None,
            response="请输入后台密码。这个请求不会保存到聊天记忆中。",
        )

    pending = bool(session.get(ADMIN_GATE_PENDING_KEY)) or bool(is_gate_pending and is_gate_pending())
    if not pending:
        return None

    if admin_auth.enabled and verify_password(normalized, admin_auth.password_hash):
        session.pop(ADMIN_GATE_PENDING_KEY, None)
        if clear_gate_pending is not None:
            clear_gate_pending()
        session[admin_auth.session_key] = True
        admin_url = "/__admin"
        if ticket_issuer is not None:
            admin_url = f"/__admin?ticket={ticket_issuer()}"
        return ChatResponse(
            thread_id=thread_id,
            mode=None,
            analysis_object=None,
            growth_card=None,
            archive=None,
            response=f"后台验证通过。隐藏后台地址：{admin_url}",
        )

    session[ADMIN_GATE_PENDING_KEY] = True
    if mark_gate_pending is not None:
        mark_gate_pending()
    return ChatResponse(
        thread_id=thread_id,
        mode=None,
        analysis_object=None,
        growth_card=None,
        archive=None,
        response="后台密码错误，请重新输入后台密码。这个请求不会保存到聊天记忆中。",
    )


@router.get("/", include_in_schema=False)
def home(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """主页：登录后可访问。"""
    if auth.enabled and not _session_is_authenticated(request.session):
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


@router.get("/archive", include_in_schema=False)
def archive_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """归档中心页面：登录后可访问，专门承载归档浏览与回看。"""
    if auth.enabled and not _session_is_authenticated(request.session):
        logger.info(
            "未登录，归档页跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not ARCHIVE_FILE.exists():
        logger.error("归档页文件不存在：%s", ARCHIVE_FILE)
        raise HTTPException(status_code=500, detail="archive.html not found")

    logger.info(
        "返回归档页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(ARCHIVE_FILE)


@router.get("/settings", include_in_schema=False)
def settings_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """设置页面：登录后可访问，承载用户资料、模型和偏好配置。"""
    if auth.enabled and not _session_is_authenticated(request.session):
        logger.info(
            "未登录，设置页跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not SETTINGS_FILE.exists():
        logger.error("设置页文件不存在：%s", SETTINGS_FILE)
        raise HTTPException(status_code=500, detail="settings.html not found")

    logger.info(
        "返回设置页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(SETTINGS_FILE)


@router.get("/library", include_in_schema=False)
def library_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """图书馆页面：登录后可访问，承载书架与阅读器。"""
    if auth.enabled and not _session_is_authenticated(request.session):
        logger.info(
            "未登录，图书馆页跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not LIBRARY_FILE.exists():
        logger.error("图书馆页文件不存在：%s", LIBRARY_FILE)
        raise HTTPException(status_code=500, detail="library.html not found")

    logger.info(
        "返回图书馆页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(LIBRARY_FILE)


@router.get("/tasks", include_in_schema=False)
def tasks_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """任务中心页面：登录后可访问，承载任务设置、排期、统计与回顾。"""
    if auth.enabled and not _session_is_authenticated(request.session):
        logger.info(
            "未登录，任务中心页跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not TASKS_FILE.exists():
        logger.error("任务中心页文件不存在：%s", TASKS_FILE)
        raise HTTPException(status_code=500, detail="tasks.html not found")

    logger.info(
        "返回任务中心页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(TASKS_FILE)


@router.get("/daily-record", include_in_schema=False)
def daily_record_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """每日记录页面：登录后可访问，承载状态、手记与复盘。"""
    if auth.enabled and not _session_is_authenticated(request.session):
        logger.info(
            "未登录，每日记录页跳转到登录页：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return RedirectResponse(url="/login", status_code=303)

    if not DAILY_RECORD_FILE.exists():
        logger.error("每日记录页文件不存在：%s", DAILY_RECORD_FILE)
        raise HTTPException(status_code=500, detail="daily-record.html not found")

    logger.info(
        "返回每日记录页：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(DAILY_RECORD_FILE)


@router.get("/tasks/tag-options", response_model=TaskTagOptionsResponse)
def task_tag_options(
    request: Request,
    _: UserRecord = Depends(require_current_user),
) -> TaskTagOptionsResponse:
    logger.info("返回任务标签候选列表：请求ID：%s", _request_id(request))
    return TaskTagOptionsResponse(tags=TASK_TAG_OPTIONS)


@router.post("/tasks/ai-parse", response_model=TaskAiParseResponse)
def task_ai_parse(
    payload: TaskAiParseRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> TaskAiParseResponse:
    text = (payload.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="任务描述不能为空")

    state_record = service.chat_repository.get_task_center_state(user_id=user.id)
    templates: list[dict[str, Any]] = []
    if state_record and isinstance(state_record.state, dict):
        loaded_templates = state_record.state.get("templates")
        if isinstance(loaded_templates, list):
            templates = [item for item in loaded_templates if isinstance(item, dict)]

    # 这里只生成“模板草稿 + 计划草稿”，不触发任何落库动作，真正保存必须由前端确认后走 /tasks/state。
    draft = build_task_ai_draft(text=text, templates=templates)
    template_match_payload = {key: value for key, value in draft.template_match.items() if key != "template"}
    logger.info(
        "任务中心一句话创建完成草稿解析：请求ID：%s 用户：%s 匹配模板：%s",
        _request_id(request),
        user.id,
        bool(template_match_payload.get("matched")),
    )
    return TaskAiParseResponse(
        parsed=draft.parsed,
        template_match=template_match_payload,
        template_draft=draft.template_draft,
        plan_draft=draft.plan_draft,
    )


@router.get("/tasks/state", response_model=TaskCenterStateResponse)
def get_task_center_state(
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> TaskCenterStateResponse:
    record = service.chat_repository.get_task_center_state(user_id=user.id)
    if record is None:
        return TaskCenterStateResponse(state={}, updated_at=None)
    return TaskCenterStateResponse(state=record.state, updated_at=record.updated_at)


@router.put("/tasks/state", response_model=TaskCenterStateResponse)
def save_task_center_state(
    payload: TaskCenterStateUpdateRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> TaskCenterStateResponse:
    normalized_state = _normalize_task_center_state(payload.state)
    saved = service.chat_repository.upsert_task_center_state(
        user_id=user.id,
        state=normalized_state,
    )
    logger.info("保存任务中心状态：请求ID：%s 用户：%s", _request_id(request), user.id)
    return TaskCenterStateResponse(state=saved.state, updated_at=saved.updated_at)


@router.get("/daily-record/state", response_model=DailyRecordStateResponse)
def get_daily_record_state(
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> DailyRecordStateResponse:
    record = service.chat_repository.get_daily_record_state(user_id=user.id)
    if record is None:
        return DailyRecordStateResponse(state={}, updated_at=None)
    return DailyRecordStateResponse(state=record.state, updated_at=record.updated_at)


@router.put("/daily-record/state", response_model=DailyRecordStateResponse)
def save_daily_record_state(
    payload: DailyRecordStateUpdateRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> DailyRecordStateResponse:
    normalized_state = _normalize_daily_record_state(payload.state)
    saved = service.chat_repository.upsert_daily_record_state(
        user_id=user.id,
        state=normalized_state,
    )
    logger.info("保存每日记录状态：请求ID：%s 用户：%s", _request_id(request), user.id)
    return DailyRecordStateResponse(state=saved.state, updated_at=saved.updated_at)


@router.post("/daily-record/insight", response_model=DailyRecordInsightResponse)
def generate_daily_record_insight(
    payload: DailyRecordInsightRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> DailyRecordInsightResponse:
    """生成每日记录 AI 见解：鼓励式 + 心理学视角，避免医疗化判断。"""
    insight = _generate_daily_record_insight_content(
        payload=payload,
        request_id=_request_id(request),
        user_id=user.id,
        service=service,
    )
    generated_at = datetime.now(timezone.utc)
    logger.info("每日记录 AI 见解生成完成：请求ID：%s 用户：%s", _request_id(request), user.id)
    return DailyRecordInsightResponse(
        insight=insight,
        prompt_version="daily-record-insight-v1",
        generated_at=generated_at,
    )


@router.websocket("/ws/daily-record/insight")
async def daily_record_insight_websocket(websocket: WebSocket) -> None:
    request_id = websocket.headers.get("x-request-id", "") or uuid4().hex[:12]
    await websocket.accept()

    auth: AuthSettings | None = getattr(websocket.app.state, "auth_settings", None)
    if auth is None:
        await _send_websocket_error(websocket, status_code=500, detail="Auth settings not initialized")
        await websocket.close(code=1011)
        return
    if auth.enabled and not _session_is_authenticated(websocket.session):
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    service: ReadingService | None = getattr(websocket.app.state, "reading_service", None)
    if service is None:
        await _send_websocket_error(websocket, status_code=500, detail="ReadingService not initialized")
        await websocket.close(code=1011)
        return

    auth_service: UserAuthService | None = getattr(websocket.app.state, "user_auth_service", None)
    if auth_service is None:
        await _send_websocket_error(websocket, status_code=500, detail="User auth service not initialized")
        await websocket.close(code=1011)
        return

    current_user = _resolve_authenticated_user(
        session=websocket.session,
        auth=auth,
        auth_service=auth_service,
        fallback_user=service.get_current_user,
    )
    if current_user is None:
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    while True:
        try:
            raw_payload = await websocket.receive_json()
        except WebSocketDisconnect:
            logger.info("每日记录见解 WebSocket 客户端断开：请求ID：%s", request_id)
            return
        except Exception:
            await _send_websocket_error(websocket, status_code=400, detail="Invalid JSON payload")
            continue

        try:
            payload = DailyRecordInsightWebsocketRequest.model_validate(raw_payload)
        except ValidationError:
            await _send_websocket_error(websocket, status_code=422, detail="Invalid daily record payload")
            continue

        action = (payload.action or "").strip().lower()
        if action != "generate":
            await _send_websocket_error(websocket, status_code=400, detail="Unsupported action")
            continue

        await websocket.send_json({"type": "accepted", "action": action, "date": payload.date})
        try:
            request_payload = DailyRecordInsightRequest.model_validate(payload.model_dump())
            insight = _generate_daily_record_insight_content(
                payload=request_payload,
                request_id=request_id,
                user_id=current_user.id,
                service=service,
            )
            for chunk in _chunk_text_for_websocket(insight):
                await websocket.send_json({"type": "chunk", "content": chunk})
            generated_at = datetime.now(timezone.utc)
            await websocket.send_json(
                {
                    "type": "done",
                    "insight": insight,
                    "prompt_version": "daily-record-insight-v1",
                    "generated_at": generated_at.isoformat().replace("+00:00", "Z"),
                }
            )
        except Exception as exc:
            logger.exception("每日记录见解 WebSocket 生成失败：请求ID：%s 用户：%s 错误：%s", request_id, current_user.id, exc)
            await _send_websocket_error(websocket, status_code=500, detail=f"daily record insight failed: {exc}")


@router.get("/storage/object/{object_name:path}", include_in_schema=False)
def storage_object_content(
    object_name: str,
    _: UserRecord = Depends(require_current_user),
    storage: DocumentStorage = Depends(get_document_storage),
) -> Response:
    """Serve private stored objects back through the app so browser media can reuse auth cookies."""
    try:
        stored = storage.load(object_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="stored object not found") from exc

    return Response(content=stored.content, media_type=stored.content_type)


@router.get("/favicon.ico", include_in_schema=False)
def favicon():
    """兼容优先请求根路径 favicon 的浏览器。"""
    if not FAVICON_PNG_FILE.exists():
        logger.error("favicon 文件不存在：%s", FAVICON_PNG_FILE)
        raise HTTPException(status_code=500, detail="favicon.png not found")
    return FileResponse(FAVICON_PNG_FILE, media_type="image/png")


@router.get("/login", include_in_schema=False)
def login_page(request: Request, auth: AuthSettings = Depends(get_auth_settings)):
    """登录页。"""
    if not auth.enabled:
        logger.info("认证已关闭，登录页跳回主页：请求ID：%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if _session_is_authenticated(request.session):
        logger.info("已登录，登录页跳回主页：请求ID：%s", _request_id(request))
        return RedirectResponse(url="/", status_code=303)

    if not LOGIN_FILE.exists():
        logger.error("登录页文件不存在：%s", LOGIN_FILE)
        raise HTTPException(status_code=500, detail="login.html not found")

    logger.info("返回登录页：请求ID：%s", _request_id(request))
    return FileResponse(LOGIN_FILE)


@router.get("/help/user-manual", include_in_schema=False, response_class=HTMLResponse)
def help_user_manual(
    request: Request,
    _: None = Depends(require_auth),
) -> HTMLResponse:
    """为前端帮助弹窗提供已渲染的用户手册 HTML。"""
    logger.info("返回用户手册弹窗内容：请求ID：%s", _request_id(request))
    return HTMLResponse(render_user_manual_html())


@router.get("/help/assets/{asset_path:path}", include_in_schema=False)
def help_user_manual_asset(
    asset_path: str,
    request: Request,
    _: None = Depends(require_auth),
):
    """把手册里引用的图片限制在 docs 目录内对外提供。"""
    try:
        file_path = resolve_help_asset_path(asset_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="help asset not found")

    logger.info(
        "返回用户手册资源：请求ID：%s 资源：%s",
        _request_id(request),
        file_path.name,
    )
    return FileResponse(file_path)


@router.post("/auth/register/send-code", response_model=LoginResponse, include_in_schema=False)
def send_registration_code(
    payload: SendVerificationCodeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    auth: AuthSettings = Depends(get_auth_settings),
    auth_service: UserAuthService = Depends(get_user_auth_service),
    email_sender: VerificationEmailSender = Depends(get_verification_email_sender),
) -> LoginResponse:
    if not auth.enabled:
        return LoginResponse(success=False, message="Auth disabled")

    try:
        issued = auth_service.issue_registration_code(
            email=payload.email,
            client_ip=_client_host(request),
        )
    except VerificationRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # 发信放到背景任务里，避免 SMTP 往返时间拖慢注册入口的接口响应。
    background_tasks.add_task(
        email_sender.send_verification_code,
        email=payload.email,
        code=issued.code,
        expires_in_seconds=issued.expires_in_seconds,
    )
    return LoginResponse(success=True, message="验证码已发送")


@router.post("/auth/register", response_model=LoginResponse, include_in_schema=False)
def register(
    payload: RegisterRequest,
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> LoginResponse:
    if not auth.enabled:
        request.session.clear()
        _login_user_session(request, auth_service.chat_repository.get_default_user())
        return LoginResponse(success=True, message="Auth disabled")

    try:
        user = auth_service.register_user(
            email=payload.email,
            code=payload.code,
            password=payload.password,
            confirm_password=payload.confirm_password,
        )
    except VerificationCodeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    request.session.clear()
    _login_user_session(request, user)
    return LoginResponse(success=True, message="注册成功")


@router.post("/auth/legacy-login", response_model=LoginResponse, include_in_schema=False)
def login(
    payload: LoginRequest,
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> LoginResponse:
    return login_v2(payload=payload, request=request, auth=auth, auth_service=auth_service)


@router.post("/auth/legacy-logout", response_model=LoginResponse, include_in_schema=False)
def logout(request: Request) -> LoginResponse:
    """退出登录。"""
    request.session.clear()
    logger.info(
        "退出登录成功：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return LoginResponse(success=True, message="已退出登录")


@router.get("/auth/legacy-status", response_model=LoginResponse, include_in_schema=False)
def auth_status(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> LoginResponse:
    return auth_status_v2(request=request, auth=auth)


@router.post("/auth/login", response_model=LoginResponse, include_in_schema=False)
def login_v2(
    payload: LoginRequest,
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> LoginResponse:
    if not auth.enabled:
        request.session.clear()
        _login_user_session(request, auth_service.chat_repository.get_default_user())
        return LoginResponse(success=True, message="Auth disabled")

    try:
        user = auth_service.authenticate_user(email=payload.email, password=payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if user is None:
        raise HTTPException(status_code=401, detail="邮箱或密码错误")

    request.session.clear()
    _login_user_session(request, user)
    return LoginResponse(success=True, message="登录成功")


@router.post("/auth/logout", response_model=LoginResponse, include_in_schema=False)
def logout_v2(request: Request) -> LoginResponse:
    request.session.clear()
    return LoginResponse(success=True, message="已退出登录")


@router.get("/auth/status", response_model=LoginResponse, include_in_schema=False)
def auth_status_v2(
    request: Request,
    auth: AuthSettings = Depends(get_auth_settings),
) -> LoginResponse:
    authed = (not auth.enabled) or _session_is_authenticated(request.session)
    return LoginResponse(success=authed, message="已登录" if authed else "未登录")


@router.get("/__admin", include_in_schema=False)
def admin_page(request: Request):
    """隐藏后台页面。主界面不提供入口。"""
    if not ADMIN_FILE.exists():
        logger.error("后台页面文件不存在：%s", ADMIN_FILE)
        raise HTTPException(status_code=500, detail="admin.html not found")
    logger.info(
        "返回隐藏后台页面：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    return FileResponse(ADMIN_FILE)


@router.get("/admin/auth/status", response_model=LoginResponse, include_in_schema=False)
def admin_auth_status(
    request: Request,
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
) -> LoginResponse:
    authed = admin_auth.enabled and bool(request.session.get(admin_auth.session_key))
    return LoginResponse(success=authed, message="后台已登录" if authed else "后台未登录")


@router.post("/admin/auth/login", response_model=LoginResponse, include_in_schema=False)
def admin_login(
    payload: PasswordOnlyLoginRequest,
    request: Request,
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
) -> LoginResponse:
    if not admin_auth.enabled:
        raise HTTPException(status_code=404, detail="Admin disabled")
    if verify_password(payload.password, admin_auth.password_hash):
        request.session[admin_auth.session_key] = True
        request.session.pop(ADMIN_GATE_PENDING_KEY, None)
        logger.info(
            "后台登录成功：请求ID：%s 客户端：%s",
            _request_id(request),
            _client_host(request),
        )
        return LoginResponse(success=True, message="后台登录成功")
    logger.warning(
        "后台登录失败：请求ID：%s 客户端：%s",
        _request_id(request),
        _client_host(request),
    )
    raise HTTPException(status_code=401, detail="后台密码错误")


@router.post("/admin/auth/ticket", response_model=LoginResponse, include_in_schema=False)
def admin_login_with_ticket(
    payload: AdminTicketRequest,
    request: Request,
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
) -> LoginResponse:
    if not admin_auth.enabled:
        raise HTTPException(status_code=404, detail="Admin disabled")
    if not _consume_admin_ticket(request.app, payload.token):
        raise HTTPException(status_code=401, detail="后台票据无效或已过期")
    request.session[admin_auth.session_key] = True
    request.session.pop(ADMIN_GATE_PENDING_KEY, None)
    return LoginResponse(success=True, message="后台票据验证成功")


@router.post("/admin/auth/logout", response_model=LoginResponse, include_in_schema=False)
def admin_logout(
    request: Request,
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
) -> LoginResponse:
    request.session.pop(admin_auth.session_key, None)
    request.session.pop(ADMIN_GATE_PENDING_KEY, None)
    return LoginResponse(success=True, message="后台已退出")


@router.get("/admin/users", response_model=AdminUserListResponse, include_in_schema=False)
def admin_list_users(
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_admin_auth),
) -> AdminUserListResponse:
    return AdminUserListResponse(
        users=[_admin_user_summary_response(item) for item in service.list_admin_user_summaries()]
    )


@router.get("/admin/users/{user_id}/sessions", response_model=AdminSessionListResponse, include_in_schema=False)
def admin_list_user_sessions(
    user_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_admin_auth),
) -> AdminSessionListResponse:
    return AdminSessionListResponse(
        user_id=user_id,
        sessions=[_admin_session_summary_response(item) for item in service.list_admin_sessions(user_id)],
    )


@router.get("/admin/sessions/{session_id}/turns", response_model=AdminSessionTurnsResponse, include_in_schema=False)
def admin_list_session_turns(
    session_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_admin_auth),
) -> AdminSessionTurnsResponse:
    return AdminSessionTurnsResponse(
        session_id=session_id,
        turns=[_admin_turn_response(item) for item in service.list_admin_session_turns(session_id)],
    )


@router.get(
    "/admin/users/{user_id}/long-term-facts",
    response_model=AdminUserLongTermFactsResponse,
    include_in_schema=False,
)
def admin_list_user_long_term_facts(
    user_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_admin_auth),
) -> AdminUserLongTermFactsResponse:
    return AdminUserLongTermFactsResponse(
        user_id=user_id,
        facts=service.list_admin_user_long_term_facts(user_id),
    )


@router.get(
    "/admin/sessions/{session_id}/memory-records",
    response_model=AdminSessionMemoryRecordsResponse,
    include_in_schema=False,
)
def admin_list_session_memory_records(
    session_id: str,
    service: ReadingService = Depends(get_service),
    _: None = Depends(require_admin_auth),
) -> AdminSessionMemoryRecordsResponse:
    records = service.list_admin_session_memory_records(session_id)
    return AdminSessionMemoryRecordsResponse(
        session_id=session_id,
        segments=records["segments"],
        phase_memories=records["phase_memories"],
        turn_memory_evaluations=records["turn_memory_evaluations"],
    )


@router.get(
    "/users/current",
    response_model=CurrentUserResponse,
    response_model_exclude_none=True,
)
def get_current_user(
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> CurrentUserResponse:
    return _current_user_response(settings_service.get_user_card_payload(user_id=user.id))


@router.get("/users/settings", response_model=UserSettingsResponse)
def get_user_settings(
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> UserSettingsResponse:
    return _settings_response(settings_service.get_public_settings_payload(user_id=user.id))


@router.put("/users/settings/profile", response_model=UserSettingsResponse)
def update_user_settings_profile(
    payload: UpdateUserProfileRequest,
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> UserSettingsResponse:
    settings_service.update_profile(user_id=user.id, display_name=payload.display_name)
    return _settings_response(settings_service.get_public_settings_payload(user_id=user.id))


@router.post("/users/settings/avatar", response_model=CurrentUserResponse)
async def upload_user_avatar(
    file: UploadFile = File(...),
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
    storage: DocumentStorage = Depends(get_document_storage),
) -> CurrentUserResponse:
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="头像只支持图片文件")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="头像文件不能为空")
    stored = storage.save(
        filename=file.filename or "avatar.png",
        content=content,
        content_type=file.content_type,
        object_kind="avatars",
        owner_id=user.id,
    )
    updated = settings_service.update_profile(
        user_id=user.id,
        display_name=user.display_name,
        avatar_url=storage.build_access_url(stored.object_name),
    )
    return _current_user_response(settings_service.get_user_card_payload(user_id=updated.id))


@router.put("/users/settings/model", response_model=UserSettingsResponse)
def update_user_model_settings(
    payload: UpdateUserModelSettingsRequest,
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> UserSettingsResponse:
    settings_service.update_model_settings(
        user_id=user.id,
        provider=payload.provider,
        model=payload.model,
        base_url=payload.base_url,
        api_key=payload.api_key,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
    )
    return _settings_response(settings_service.get_public_settings_payload(user_id=user.id))


@router.put("/users/settings/preferences", response_model=UserSettingsResponse)
def update_user_preferences(
    payload: UpdateUserPreferencesRequest,
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> UserSettingsResponse:
    settings_service.update_preferences(
        user_id=user.id,
        language_preference=payload.language_preference,
        theme_preference=payload.theme_preference,
        notifications_enabled=payload.notifications_enabled,
        daily_reminder_enabled=payload.daily_reminder_enabled,
    )
    return _settings_response(settings_service.get_public_settings_payload(user_id=user.id))


@router.get("/users/export")
def export_user_data(
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
    service: ReadingService = Depends(get_service),
) -> Response:
    threads = []
    for session in service.list_chat_sessions(user_id=user.id):
        threads.append(
            {
                "id": session.id,
                "title": session.title,
                "book_title": session.book_title,
                "author": session.author,
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "messages": [
                    _message_response(message).model_dump(mode="json")
                    for message in service.list_chat_messages(session.id, user_id=user.id)
                ],
            }
        )
    archives = [archive.model_dump(mode="json") for archive in service.list_archives(user_id=user.id)]
    payload = settings_service.export_payload(user_id=user.id, threads=threads, archives=archives)
    filename = f"reading-growth-export-{user.id}.json"
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/users/account", response_model=LoginResponse)
def deactivate_user_account(
    request: Request,
    user: UserRecord = Depends(require_current_user),
    settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> LoginResponse:
    deactivated = settings_service.deactivate_user(user_id=user.id)
    request.session.clear()
    if not deactivated:
        raise HTTPException(status_code=400, detail="当前账号无法注销")
    return LoginResponse(success=True, message="账号已注销")


@router.get("/threads", response_model=ThreadListResponse)
def list_threads(
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> ThreadListResponse:
    threads = service.list_chat_sessions(user_id=user.id)
    return ThreadListResponse(
        user=_user_response(user),
        threads=[_session_response(item) for item in threads],
    )


@router.get("/threads/{thread_id}/messages", response_model=ThreadMessagesResponse)
def list_thread_messages(
    thread_id: str,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> ThreadMessagesResponse:
    messages = service.list_chat_messages(thread_id, user_id=user.id)
    return ThreadMessagesResponse(
        thread_id=thread_id,
        messages=[_message_response(item) for item in messages],
    )


@router.delete("/threads/{thread_id}", response_model=DeleteThreadResponse)
def delete_thread(
    thread_id: str,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> DeleteThreadResponse:
    """Soft-delete one session from the current user's visible list."""
    deleted = service.delete_chat_session(thread_id, user_id=user.id)
    if not deleted:
        raise HTTPException(status_code=404, detail="thread not found")
    return DeleteThreadResponse(success=True, thread_id=thread_id)


@router.post("/threads/{thread_id}/archive", response_model=ArchiveResponse)
def archive_thread(
    thread_id: str,
    payload: ArchiveCurrentThreadRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> ArchiveResponse:
    """Archive the current thread into one user-level stage summary."""
    try:
        archive = service.archive_current_thread(
            thread_id=thread_id,
            book_title=payload.book_title,
            author=payload.author,
            request_id=_request_id(request),
            user_id=user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ArchiveResponse(archive=_archive_response(archive))


@router.get("/archives", response_model=ArchiveListResponse)
def list_archives(
    service: ReadingService = Depends(get_service),
    user: UserRecord = Depends(require_current_user),
) -> ArchiveListResponse:
    """List current user's persisted archives across all sessions."""
    return ArchiveListResponse(
        archives=[_archive_response(item) for item in service.list_archives(user_id=user.id)]
    )


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    service: ReadingService = Depends(get_service),
    admin_auth: AdminAuthSettings = Depends(get_admin_auth_settings),
    user: UserRecord = Depends(require_current_user),
) -> ChatResponse:
    """主对话接口：调用图流程并返回结构化结果 + markdown。"""
    request_id = _request_id(request)
    admin_gate_response = _handle_admin_gate_message(
        session=request.session,
        thread_id=payload.thread_id,
        message=payload.message,
        admin_auth=admin_auth,
    )
    if admin_gate_response is not None:
        logger.info(
            "后台暗门请求已拦截且不进入记忆：请求ID：%s 线程：%s",
            request_id,
            payload.thread_id,
        )
        return admin_gate_response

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
            user_id=user.id,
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
            archive=result.archive,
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

    if auth.enabled and not _session_is_authenticated(websocket.session):
        logger.warning(
            "WebSocket 认证失败：请求ID：%s 客户端：%s",
            request_id,
            _websocket_client_host(websocket),
        )
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    admin_auth: AdminAuthSettings | None = getattr(websocket.app.state, "admin_auth_settings", None)
    if admin_auth is None:
        logger.error("WebSocket 后台认证配置不存在：请求ID：%s", request_id)
        await _send_websocket_error(websocket, status_code=500, detail="Admin auth settings not initialized")
        await websocket.close(code=1011)
        return

    service: ReadingService | None = getattr(websocket.app.state, "reading_service", None)
    if service is None:
        logger.error("WebSocket 读取服务实例失败：请求ID：%s", request_id)
        await _send_websocket_error(websocket, status_code=500, detail="ReadingService not initialized")
        await websocket.close(code=1011)
        return

    auth_service: UserAuthService | None = getattr(websocket.app.state, "user_auth_service", None)
    if auth_service is None:
        logger.error("WebSocket 用户认证服务不存在：请求ID：%s", request_id)
        await _send_websocket_error(websocket, status_code=500, detail="User auth service not initialized")
        await websocket.close(code=1011)
        return

    current_user = _resolve_authenticated_user(
        session=websocket.session,
        auth=auth,
        auth_service=auth_service,
        fallback_user=service.get_current_user,
    )
    if current_user is None:
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    session_cookie = websocket.cookies.get("session")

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

        admin_gate_response = _handle_admin_gate_message(
            session=websocket.session,
            thread_id=payload.thread_id,
            message=payload.message,
            admin_auth=admin_auth,
            ticket_issuer=lambda: _issue_admin_ticket(websocket.app),
            is_gate_pending=(
                (lambda: _is_admin_gate_pending(websocket.app, session_cookie))
                if session_cookie
                else None
            ),
            mark_gate_pending=(
                (lambda: _mark_admin_gate_pending(websocket.app, session_cookie))
                if session_cookie
                else None
            ),
            clear_gate_pending=(
                (lambda: _clear_admin_gate_pending(websocket.app, session_cookie))
                if session_cookie
                else None
            ),
        )
        if admin_gate_response is not None:
            await websocket.send_json({"type": "accepted", "thread_id": payload.thread_id})
            await websocket.send_json(
                {
                    "type": "done",
                    "thread_id": payload.thread_id,
                    "mode": None,
                    "analysis_object": None,
                    "growth_card": None,
                    "archive": None,
                    "response": admin_gate_response.response,
                }
            )
            logger.info(
                "WebSocket 后台暗门请求已拦截且不进入记忆：请求ID：%s 线程：%s",
                request_id,
                payload.thread_id,
            )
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
                user_id=current_user.id,
            )
            async for chunk in iterate_in_threadpool(stream):
                response_parts.append(chunk)
                await websocket.send_json({"type": "chunk", "content": chunk})

            response = "".join(response_parts)
            archive = service.pop_last_stream_archive(payload.thread_id)
            await websocket.send_json(
                {
                    "type": "done",
                    "thread_id": payload.thread_id,
                    "mode": None,
                    "analysis_object": None,
                    "growth_card": None,
                    "archive": archive.model_dump(mode="json") if archive else None,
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


@router.websocket("/ws/tasks/ai-create")
async def tasks_ai_websocket(websocket: WebSocket) -> None:
    request_id = websocket.headers.get("x-request-id", "") or uuid4().hex[:12]
    await websocket.accept()
    logger.info(
        "任务 AI WebSocket 连接已建立：请求ID：%s 路径：%s 客户端：%s",
        request_id,
        websocket.url.path,
        _websocket_client_host(websocket),
    )

    auth: AuthSettings | None = getattr(websocket.app.state, "auth_settings", None)
    if auth is None:
        await _send_websocket_error(websocket, status_code=500, detail="Auth settings not initialized")
        await websocket.close(code=1011)
        return
    if auth.enabled and not _session_is_authenticated(websocket.session):
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    service: ReadingService | None = getattr(websocket.app.state, "reading_service", None)
    if service is None:
        await _send_websocket_error(websocket, status_code=500, detail="ReadingService not initialized")
        await websocket.close(code=1011)
        return

    auth_service: UserAuthService | None = getattr(websocket.app.state, "user_auth_service", None)
    if auth_service is None:
        await _send_websocket_error(websocket, status_code=500, detail="User auth service not initialized")
        await websocket.close(code=1011)
        return

    current_user = _resolve_authenticated_user(
        session=websocket.session,
        auth=auth,
        auth_service=auth_service,
        fallback_user=service.get_current_user,
    )
    if current_user is None:
        await _send_websocket_error(websocket, status_code=401, detail="Unauthorized")
        await websocket.close(code=1008)
        return

    while True:
        try:
            raw_payload = await websocket.receive_json()
        except WebSocketDisconnect:
            logger.info("任务 AI WebSocket 客户端断开：请求ID：%s", request_id)
            return
        except Exception:
            await _send_websocket_error(websocket, status_code=400, detail="Invalid JSON payload")
            continue

        try:
            payload = TaskAiWebsocketRequest.model_validate(raw_payload)
        except ValidationError:
            await _send_websocket_error(websocket, status_code=422, detail="Invalid task ai payload")
            continue

        action = (payload.action or "").strip().lower()
        if action not in TASK_AI_WS_ACTIONS:
            await _send_websocket_error(websocket, status_code=400, detail="Unsupported action")
            continue

        await websocket.send_json({"type": "accepted", "action": action, "thread_id": payload.thread_id})
        _cleanup_task_ai_memories(websocket.app)
        memory_store = _task_ai_memory_store(websocket.app)
        memory_key = _task_ai_memory_key(user_id=current_user.id, thread_id=payload.thread_id)
        memory = memory_store.get(memory_key)
        if not isinstance(memory, TaskAiConversationMemory):
            memory = TaskAiConversationMemory.create(user_id=current_user.id, thread_id=payload.thread_id)
            memory_store[memory_key] = memory

        try:
            record = service.chat_repository.get_task_center_state(user_id=current_user.id)
            state_payload = record.state if record and isinstance(record.state, dict) else {}
            templates = state_payload.get("templates")
            template_list = [item for item in templates if isinstance(item, dict)] if isinstance(templates, list) else []

            if action == "generate":
                text = (payload.text or "").strip()
                if not text:
                    await _send_websocket_error(websocket, status_code=400, detail="任务描述不能为空")
                    continue
                await websocket.send_json({"type": "status", "step": "parse", "message": "正在理解你的任务描述..."})
                draft = build_task_ai_draft(text=text, templates=template_list)
                memory.parsed = draft.parsed
                await websocket.send_json({"type": "status", "step": "match", "message": "正在让模型判断模板复用策略..."})
                llm = (
                    service.user_settings_service.resolve_llm_for_user(user_id=current_user.id, fallback_llm=service.llm)
                    if service.user_settings_service
                    else service.llm
                )
                decision_kwargs = {
                    "llm": llm,
                    "text": text,
                    "parsed": draft.parsed,
                    "templates": template_list,
                    "memory": memory,
                }
                elapsed_seconds = 0
                # 模型决策放到线程执行，主事件循环持续发送进度心跳，避免长耗时时 WebSocket 因空闲断开。
                decision_task = asyncio.create_task(asyncio.to_thread(decide_template_strategy_with_llm, **decision_kwargs))
                try:
                    while True:
                        done, _ = await asyncio.wait(
                            {decision_task},
                            timeout=TASK_AI_TEMPLATE_DECISION_PROGRESS_INTERVAL_SECONDS,
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        if decision_task in done:
                            decision = decision_task.result()
                            break

                        elapsed_seconds += TASK_AI_TEMPLATE_DECISION_PROGRESS_INTERVAL_SECONDS
                        await websocket.send_json(
                            {
                                "type": "status",
                                "step": "match",
                                "message": f"正在让模型判断模板复用策略...（已等待 {elapsed_seconds} 秒）",
                            }
                        )
                        if elapsed_seconds >= TASK_AI_TEMPLATE_DECISION_TIMEOUT_SECONDS:
                            decision_task.cancel()
                            raise TimeoutError("template decision timeout")
                except TimeoutError:
                    logger.warning(
                        "任务 AI 模板策略判断超时，降级为规则匹配：请求ID：%s 线程：%s",
                        request_id,
                        payload.thread_id,
                    )
                    await websocket.send_json(
                        {
                            "type": "status",
                            "step": "fallback",
                            "message": "模型判断耗时较长，已自动切换到规则匹配继续生成。",
                        }
                    )
                    decision = decide_template_strategy_with_llm(
                        llm=None,
                        text=text,
                        parsed=draft.parsed,
                        templates=template_list,
                        memory=memory,
                    )
                normalized_candidates = _normalize_template_candidates(decision)
                template_draft = _normalize_ai_template_draft(draft.template_draft, fallback=draft.template_draft)
                memory.template_decision = {
                    "need_new_template": bool(decision.get("need_new_template")),
                    "decision_reason": str(decision.get("decision_reason") or ""),
                    "candidates": normalized_candidates,
                }
                memory.template_draft = template_draft
                memory.task_list = []
                memory.append_event(
                    "generate",
                    {
                        "text": text,
                        "parsed": memory.parsed,
                        "template_decision": memory.template_decision,
                    },
                )
                await websocket.send_json(
                    {
                        "type": "generated",
                        "thread_id": payload.thread_id,
                        "parsed": memory.parsed,
                        "template_decision": memory.template_decision,
                        "template_draft": template_draft,
                        "memory": {"history_size": len(memory.history)},
                    }
                )
                continue

            if action == "create":
                parsed = payload.parsed if isinstance(payload.parsed, dict) else memory.parsed
                if not isinstance(parsed, dict) or not parsed:
                    await _send_websocket_error(websocket, status_code=400, detail="请先执行生成步骤")
                    continue
                selected_template_id = (payload.selected_template_id or "").strip()
                strategy = (payload.template_strategy or "").strip().lower()
                if strategy not in {"reuse", "new"}:
                    strategy = "new" if bool(memory.template_decision.get("need_new_template", True)) else "reuse"

                template_draft = _normalize_ai_template_draft(
                    payload.template_draft,
                    fallback=memory.template_draft or {},
                )
                if strategy == "reuse" and not selected_template_id:
                    candidates = memory.template_decision.get("candidates") if isinstance(memory.template_decision, dict) else []
                    if isinstance(candidates, list) and candidates:
                        selected_template_id = str(candidates[0].get("template_id") or "")
                task_list = build_task_plan_list(
                    parsed=parsed,
                    template_draft=template_draft,
                    template_id=selected_template_id if strategy == "reuse" else "",
                )
                memory.parsed = parsed
                memory.template_draft = template_draft
                memory.task_list = task_list
                memory.append_event(
                    "create",
                    {
                        "template_strategy": strategy,
                        "selected_template_id": selected_template_id,
                        "task_count": len(task_list),
                    },
                )
                await websocket.send_json(
                    {
                        "type": "created",
                        "thread_id": payload.thread_id,
                        "template_strategy": strategy,
                        "selected_template_id": selected_template_id,
                        "task_list": task_list,
                        "memory": {"history_size": len(memory.history)},
                    }
                )
                continue

            # action == "confirm"
            strategy = (payload.template_strategy or "").strip().lower()
            if strategy not in {"reuse", "new"}:
                strategy = "new" if bool(memory.template_decision.get("need_new_template", True)) else "reuse"
            selected_template_id = (payload.selected_template_id or "").strip()
            task_rows = _normalize_ai_task_list(payload.task_list if payload.task_list is not None else memory.task_list)
            selected_tasks = [item for item in task_rows if item.get("selected")]
            if not selected_tasks:
                await _send_websocket_error(websocket, status_code=400, detail="请至少选择一条任务计划")
                continue

            templates_state = state_payload.get("templates")
            plans_state = state_payload.get("plans")
            templates_rows = [item for item in templates_state if isinstance(item, dict)] if isinstance(templates_state, list) else []
            plans_rows = [item for item in plans_state if isinstance(item, dict)] if isinstance(plans_state, list) else []
            now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

            template_obj: dict[str, Any] | None = None
            created_template = False
            if strategy == "reuse":
                if not selected_template_id:
                    candidates = memory.template_decision.get("candidates") if isinstance(memory.template_decision, dict) else []
                    if isinstance(candidates, list) and candidates:
                        selected_template_id = str(candidates[0].get("template_id") or "")
                template_obj = next((item for item in templates_rows if str(item.get("id") or "") == selected_template_id), None)
                if template_obj is None:
                    await _send_websocket_error(websocket, status_code=400, detail="复用模板不存在，请重新生成")
                    continue
            else:
                template_draft = _normalize_ai_template_draft(payload.template_draft, fallback=memory.template_draft)
                template_obj = {
                    "id": f"tpl-{uuid4().hex[:10]}",
                    "title": template_draft["title"],
                    "priority": template_draft["priority"],
                    "duration": int(template_draft["duration"]),
                    "tag": template_draft["tag"],
                    "color": template_draft["color"],
                    "icon": template_draft["icon"],
                    "note": template_draft["note"],
                    "createdAt": now_iso,
                    "updatedAt": now_iso,
                }
                templates_rows.append(template_obj)
                created_template = True

            created_plan_ids: list[str] = []
            for row in selected_tasks:
                plan_id = f"plan-{uuid4().hex[:10]}"
                created_plan_ids.append(plan_id)
                plans_rows.append(
                    {
                        "id": plan_id,
                        "templateId": str(template_obj.get("id") or ""),
                        "title": row["title"],
                        "startAt": f'{row["startDate"]}T{row["time"]}',
                        "kind": row["kind"],
                        "cycle": row["cycle"],
                        "priority": row["priority"],
                        "duration": int(row["duration"]),
                        "color": row["color"],
                        "icon": row["icon"],
                        "note": row["note"],
                        "tag": row["tag"],
                        "progressByDate": {},
                        "isDeleted": False,
                        "deletedAt": None,
                        "createdAt": now_iso,
                        "updatedAt": now_iso,
                    }
                )

            next_state = dict(state_payload)
            next_state["templates"] = templates_rows
            next_state["plans"] = plans_rows
            saved = service.chat_repository.upsert_task_center_state(
                user_id=current_user.id,
                state=_normalize_task_center_state(next_state),
            )
            memory.task_list = task_rows
            memory.append_event(
                "confirm",
                {
                    "template_strategy": strategy,
                    "created_template": created_template,
                    "created_plan_ids": created_plan_ids,
                },
            )
            await websocket.send_json(
                {
                    "type": "confirmed",
                    "thread_id": payload.thread_id,
                    "created_template": created_template,
                    "template": {
                        "id": str(template_obj.get("id") or ""),
                        "title": str(template_obj.get("title") or ""),
                    },
                    "created_plan_ids": created_plan_ids,
                    "state": saved.state,
                    "memory": {"history_size": len(memory.history)},
                }
            )
        except Exception as exc:
            logger.exception("任务 AI WebSocket 处理失败：请求ID：%s 动作：%s 错误：%s", request_id, action, exc)
            await _send_websocket_error(websocket, status_code=500, detail=f"task ai failed: {exc}")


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


@router.post("/library/books/upload", response_model=LibraryBook)
async def upload_library_book(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    author: str | None = Form(default=None),
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> LibraryBook:
    """上传 EPUB/PDF 图书并返回书架元数据。"""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="empty file")
    try:
        book = library_service.upload_book(
            user_id=user.id,
            filename=file.filename or "uploaded-book",
            content=content,
            content_type=file.content_type,
            title=title,
            author=author,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info(
        "图书上传完成：请求ID：%s 用户：%s 图书：%s 格式：%s",
        _request_id(request),
        user.id,
        book.id,
        book.format,
    )
    return book


@router.get("/library/books", response_model=LibraryBookListResponse)
def list_library_books(
    request: Request,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> LibraryBookListResponse:
    """返回当前用户书架列表。"""
    books = library_service.list_books(user_id=user.id)
    logger.info("读取书架列表成功：请求ID：%s 用户：%s 数量：%d", _request_id(request), user.id, len(books))
    return LibraryBookListResponse(books=books)


@router.get("/library/books/{book_id}", response_model=LibraryBook)
def get_library_book(
    book_id: str,
    request: Request,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> LibraryBook:
    """返回单本书的基础元数据。"""
    try:
        book = library_service.get_book(user_id=user.id, book_id=book_id)
    except LibraryBookNotFoundError as exc:
        raise HTTPException(status_code=404, detail="book not found") from exc
    logger.info("读取图书详情成功：请求ID：%s 用户：%s 图书：%s", _request_id(request), user.id, book_id)
    return book


@router.get("/library/books/{book_id}/pages", response_model=LibraryBookPagesResponse)
def get_library_book_pages(
    book_id: str,
    request: Request,
    current_page: int = 1,
    window_size: int = 10,
    font_scale: float = 1.0,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> LibraryBookPagesResponse:
    """按页返回当前页前后的窗口内容。"""
    try:
        book, window = library_service.get_page_window(
            user_id=user.id,
            book_id=book_id,
            current_page=current_page,
            window_size=window_size,
            font_scale=font_scale,
        )
    except LibraryBookNotFoundError as exc:
        raise HTTPException(status_code=404, detail="book not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    logger.info(
        "读取图书分页成功：请求ID：%s 用户：%s 图书：%s 当前页：%d 窗口：%d",
        _request_id(request),
        user.id,
        book_id,
        current_page,
        window_size,
    )
    return LibraryBookPagesResponse(
        book=book,
        current_page=window.current_page,
        total_pages=window.total_pages,
        start_page=window.start_page,
        end_page=window.end_page,
        pages=window.pages,
    )


@router.put("/library/books/{book_id}/reading-state", response_model=LibraryBook)
def update_library_book_reading_state(
    book_id: str,
    payload: LibraryBookReadingStateUpdateRequest,
    request: Request,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> LibraryBook:
    """显式更新阅读进度，覆盖缓存窗口内翻页未触发拉取的场景。"""
    try:
        book = library_service.update_reading_state(
            user_id=user.id,
            book_id=book_id,
            current_page=payload.current_page,
            font_scale=payload.font_scale,
        )
    except LibraryBookNotFoundError as exc:
        raise HTTPException(status_code=404, detail="book not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info(
        "更新图书阅读状态成功：请求ID：%s 用户：%s 图书：%s 页码：%d",
        _request_id(request),
        user.id,
        book_id,
        payload.current_page,
    )
    return book


@router.delete("/library/books/{book_id}", response_model=DeleteLibraryBookResponse)
def delete_library_book(
    book_id: str,
    request: Request,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> DeleteLibraryBookResponse:
    """从当前用户书架中移除一本书。"""
    try:
        library_service.delete_book(user_id=user.id, book_id=book_id)
    except LibraryBookNotFoundError as exc:
        raise HTTPException(status_code=404, detail="book not found") from exc
    logger.info("删除图书成功：请求ID：%s 用户：%s 图书：%s", _request_id(request), user.id, book_id)
    return DeleteLibraryBookResponse(success=True, book_id=book_id)


@router.post("/library/books/batch-delete", response_model=DeleteLibraryBooksResponse)
def batch_delete_library_books(
    payload: BatchDeleteLibraryBooksRequest,
    request: Request,
    library_service: LibraryService = Depends(get_library_service),
    user: UserRecord = Depends(require_current_user),
) -> DeleteLibraryBooksResponse:
    """从当前用户书架中批量移除图书。"""
    deleted_book_ids, missing_book_ids = library_service.delete_books(
        user_id=user.id,
        book_ids=payload.book_ids,
    )
    logger.info(
        "批量删除图书完成：请求ID：%s 用户：%s 删除：%d 缺失：%d",
        _request_id(request),
        user.id,
        len(deleted_book_ids),
        len(missing_book_ids),
    )
    return DeleteLibraryBooksResponse(
        success=True,
        deleted_book_ids=deleted_book_ids,
        missing_book_ids=missing_book_ids,
    )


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
