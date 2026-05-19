from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Protocol
from uuid import uuid4

from app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class UserRecord:
    id: str
    username: str
    display_name: str
    avatar_url: str | None = None


@dataclass(frozen=True)
class UserAuthAccountRecord:
    user_id: str
    email: str
    password_hash: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class UserSettingsRecord:
    user_id: str
    llm_provider: str | None
    llm_model: str | None
    llm_base_url: str | None
    llm_api_key_encrypted: str | None
    llm_temperature: float | None
    llm_max_tokens: int | None
    language_preference: str
    theme_preference: str
    notifications_enabled: bool
    daily_reminder_enabled: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ChatSessionRecord:
    id: str
    user_id: str
    title: str
    book_title: str | None
    author: str | None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None
    message_count: int


@dataclass(frozen=True)
class ChatMessageRecord:
    id: str
    session_id: str
    user_id: str
    role: str
    content: str
    created_at: datetime
    mode: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0


@dataclass(frozen=True)
class AdminUserSummaryRecord:
    id: str
    username: str
    display_name: str
    session_count: int
    message_count: int
    turn_count: int
    total_tokens: int
    avg_duration_ms: int
    last_message_at: datetime | None


@dataclass(frozen=True)
class AdminSessionSummaryRecord:
    id: str
    user_id: str
    title: str
    book_title: str | None
    author: str | None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None
    message_count: int
    turn_count: int
    total_tokens: int
    avg_duration_ms: int


@dataclass(frozen=True)
class ChatTurnRecord:
    session_id: str
    turn_index: int
    user_message: ChatMessageRecord
    assistant_message: ChatMessageRecord | None
    mode: str | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    duration_ms: int
    created_at: datetime


@dataclass(frozen=True)
class TaskCenterStateRecord:
    user_id: str
    state: dict[str, Any]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class DailyRecordStateRecord:
    user_id: str
    state: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ChatRepository(Protocol):
    def get_default_user(self) -> UserRecord:
        ...

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        ...

    def get_auth_account_by_email(self, *, email: str) -> UserAuthAccountRecord | None:
        ...

    def get_auth_account_by_user_id(self, *, user_id: str) -> UserAuthAccountRecord | None:
        ...

    def create_user_account(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
    ) -> UserRecord:
        ...

    def upsert_session(
        self,
        *,
        session_id: str,
        user_id: str,
        title: str,
        book_title: str | None,
        author: str | None,
    ) -> ChatSessionRecord:
        ...

    def append_message(
        self,
        *,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        created_at: datetime | None = None,
        mode: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        duration_ms: int = 0,
    ) -> ChatMessageRecord:
        ...

    def list_sessions(self, *, user_id: str) -> list[ChatSessionRecord]:
        ...

    def soft_delete_session(self, *, session_id: str, user_id: str) -> bool:
        ...

    def list_messages(self, *, session_id: str, user_id: str | None = None) -> list[ChatMessageRecord]:
        ...

    def list_recent_messages(self, *, session_id: str, limit: int = 12) -> list[ChatMessageRecord]:
        ...

    def list_users(self) -> list[UserRecord]:
        ...

    def list_admin_user_summaries(self) -> list[AdminUserSummaryRecord]:
        ...

    def list_admin_sessions(self, *, user_id: str) -> list[AdminSessionSummaryRecord]:
        ...

    def list_session_turns(self, *, session_id: str) -> list[ChatTurnRecord]:
        ...

    def update_user_profile(
        self,
        *,
        user_id: str,
        display_name: str,
        avatar_url: str | None = None,
    ) -> UserRecord:
        ...

    def get_user_settings(self, *, user_id: str) -> UserSettingsRecord | None:
        ...

    def upsert_user_settings(
        self,
        *,
        user_id: str,
        llm_provider: str | None,
        llm_model: str | None,
        llm_base_url: str | None,
        llm_api_key_encrypted: str | None,
        llm_temperature: float | None,
        llm_max_tokens: int | None,
        language_preference: str,
        theme_preference: str,
        notifications_enabled: bool,
        daily_reminder_enabled: bool,
    ) -> UserSettingsRecord:
        ...

    def deactivate_user(self, *, user_id: str) -> bool:
        ...

    def get_task_center_state(self, *, user_id: str) -> TaskCenterStateRecord | None:
        ...

    def upsert_task_center_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> TaskCenterStateRecord:
        ...

    def get_daily_record_state(self, *, user_id: str) -> DailyRecordStateRecord | None:
        ...

    def upsert_daily_record_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> DailyRecordStateRecord:
        ...


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


_TASK_PRIORITY_VALUES = {"high", "medium", "low"}
_TASK_CYCLE_VALUES = {"once", "daily", "weekly", "monthly"}
_TASK_STATUS_VALUES = {"todo", "in_progress", "done"}
_TASK_KIND_VALUES = {"task", "goal"}
_DAY_KEY_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TASK_CENTER_UI_STATE_KEYS = (
    "view",
    "todaySort",
    "calendarDrawerSort",
    "planKindFilter",
    "selectedDate",
    "calendarYear",
    "calendarMonth",
    "selectedPlanIds",
    "planSelectionMode",
)


def _parse_iso_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _format_iso_utc(value: datetime) -> str:
    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return aware.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _format_local_wall_time(value: datetime) -> str:
    """Format datetime as timezone-free wall-clock text for task plan start times."""
    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    # Persist and return task startAt as a local wall-clock string to avoid frontend timezone shifts.
    normalized = aware.astimezone(timezone.utc)
    return normalized.strftime("%Y-%m-%dT%H:%M:%S")


def _safe_text(value: Any, default: str) -> str:
    if isinstance(value, str):
        text = value.strip()
        return text if text else default
    return default


def _safe_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_task_kind(value: Any) -> str:
    kind = _safe_text(value, "task").lower()
    return kind if kind in _TASK_KIND_VALUES else "task"


def _normalize_task_status(value: Any, *, kind: str) -> str:
    status = _safe_text(value, "todo")
    if status not in _TASK_STATUS_VALUES:
        status = "todo"
    # 目标任务只允许“新建/完成”，不保留进行中状态。
    if kind == "goal" and status == "in_progress":
        return "todo"
    return status


def _normalize_task_duration(value: Any, *, kind: str, default: int = 30) -> int:
    if kind == "goal":
        return 0
    return max(5, _safe_int(value, default))


def _ensure_iso_timestamp(value: Any, fallback: datetime) -> str:
    parsed = _parse_iso_datetime(value)
    if parsed is None:
        return _format_iso_utc(fallback)
    return _format_iso_utc(parsed)


def _ensure_task_start_at(value: Any, fallback: datetime) -> str:
    parsed = _parse_iso_datetime(value)
    if parsed is None:
        return _format_local_wall_time(fallback)
    return _format_local_wall_time(parsed)


def _normalize_day_key(value: Any) -> str:
    day_key = _safe_text(value, "")
    if not day_key or not _DAY_KEY_PATTERN.fullmatch(day_key):
        return ""
    return day_key


def _normalize_daily_record_entry(raw: Any, *, day_key: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    status = raw.get("status") if isinstance(raw.get("status"), dict) else {}
    journal = raw.get("journal") if isinstance(raw.get("journal"), dict) else {}
    insight = raw.get("insight") if isinstance(raw.get("insight"), dict) else {}
    legacy_emotion = raw.get("emotion") if isinstance(raw.get("emotion"), dict) else {}
    content = _safe_text(
        insight.get("content") if isinstance(insight, dict) else "",
        "",
    ) or _safe_text(insight.get("text") if isinstance(insight, dict) else "", "") or _safe_text(
        legacy_emotion.get("ai_hint"), ""
    )
    updated_at = _safe_text(
        insight.get("updated_at") if isinstance(insight, dict) else "",
        "",
    ) or _safe_text(insight.get("updatedAt") if isinstance(insight, dict) else "", "")
    prompt_version = _safe_text(
        insight.get("prompt_version") if isinstance(insight, dict) else "",
        "",
    ) or _safe_text(insight.get("promptVersion") if isinstance(insight, dict) else "", "")
    return {
        "date": day_key,
        "status": {
            "mood": _safe_text(status.get("mood"), ""),
            "energy": _safe_text(status.get("energy"), ""),
            "focus": _safe_text(status.get("focus"), ""),
            "completion": _safe_text(status.get("completion"), ""),
            "summary": _safe_text(status.get("summary"), ""),
        },
        "journal": {
            "happened": _safe_text(journal.get("happened"), ""),
            "thoughts": _safe_text(journal.get("thoughts"), ""),
        },
        "insight": {
            "content": content,
            "updated_at": updated_at,
            "prompt_version": prompt_version,
        },
    }


def _extract_daily_record_payload(raw_state: Any) -> tuple[bool, str, dict[str, dict[str, Any]]]:
    payload = raw_state if isinstance(raw_state, dict) else {}
    touched = "dailyRecordDate" in payload or "dailyRecords" in payload
    selected_date = _normalize_day_key(payload.get("dailyRecordDate"))
    records_payload = payload.get("dailyRecords")
    normalized_records: dict[str, dict[str, Any]] = {}
    if isinstance(records_payload, dict):
        for day_key_raw, record_payload in records_payload.items():
            day_key = _normalize_day_key(day_key_raw)
            if not day_key:
                continue
            normalized = _normalize_daily_record_entry(record_payload, day_key=day_key)
            if normalized is None:
                continue
            normalized_records[day_key] = normalized
    return touched, selected_date, normalized_records


def _normalize_task_template_payload(raw: Any, *, fallback_now: datetime) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    template_id = _safe_text(raw.get("id"), "")
    if not template_id:
        return None
    priority = _safe_text(raw.get("priority"), "medium")
    if priority not in _TASK_PRIORITY_VALUES:
        priority = "medium"
    return {
        "id": template_id,
        "title": _safe_text(raw.get("title"), "未命名模板"),
        "priority": priority,
        "duration": max(5, _safe_int(raw.get("duration"), 30)),
        "tag": _safe_text(raw.get("tag"), "未分类"),
        "color": _safe_text(raw.get("color"), "#5f79d6"),
        "icon": _safe_text(raw.get("icon"), "menu_book"),
        "note": _safe_text(raw.get("note"), ""),
        "createdAt": _ensure_iso_timestamp(raw.get("createdAt"), fallback_now),
        "updatedAt": _ensure_iso_timestamp(raw.get("updatedAt"), fallback_now),
    }


def _normalize_task_plan_payload(raw: Any, *, fallback_now: datetime) -> tuple[dict[str, Any], dict[str, str]] | None:
    if not isinstance(raw, dict):
        return None
    plan_id = _safe_text(raw.get("id"), "")
    if not plan_id:
        return None
    cycle = _safe_text(raw.get("cycle"), "once")
    if cycle not in _TASK_CYCLE_VALUES:
        cycle = "once"
    kind = _normalize_task_kind(raw.get("kind"))
    priority = _safe_text(raw.get("priority"), "medium")
    if priority not in _TASK_PRIORITY_VALUES:
        priority = "medium"
    is_deleted = bool(raw.get("isDeleted"))
    deleted_at_value = raw.get("deletedAt")
    deleted_at = _ensure_iso_timestamp(deleted_at_value, fallback_now) if is_deleted and deleted_at_value else None
    progress_payload = raw.get("progressByDate")
    progress_map: dict[str, str] = {}
    if isinstance(progress_payload, dict):
        for day_key_raw, status_raw in progress_payload.items():
            day_key = _safe_text(day_key_raw, "")
            if not day_key:
                continue
            status = _normalize_task_status(status_raw, kind=kind)
            progress_map[day_key] = status
    plan = {
        "id": plan_id,
        "templateId": _safe_text(raw.get("templateId"), ""),
        "title": _safe_text(raw.get("title"), "未命名计划"),
        "startAt": _ensure_task_start_at(raw.get("startAt"), fallback_now),
        "kind": kind,
        "cycle": cycle,
        "priority": priority,
        "duration": _normalize_task_duration(raw.get("duration"), kind=kind),
        "color": _safe_text(raw.get("color"), "#5f79d6"),
        "icon": _safe_text(raw.get("icon"), "menu_book"),
        "note": _safe_text(raw.get("note"), ""),
        "tag": _safe_text(raw.get("tag"), "未分类"),
        "createdAt": _ensure_iso_timestamp(raw.get("createdAt"), fallback_now),
        "updatedAt": _ensure_iso_timestamp(raw.get("updatedAt"), fallback_now),
        "isDeleted": is_deleted,
        "deletedAt": deleted_at,
    }
    return plan, progress_map


def _normalize_task_center_payload(
    raw_state: Any,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[tuple[dict[str, Any], dict[str, str]]]]:
    payload = raw_state if isinstance(raw_state, dict) else {}
    now = utcnow()
    ui_state: dict[str, Any] = {}
    for key in _TASK_CENTER_UI_STATE_KEYS:
        if key not in payload:
            continue
        if key == "selectedPlanIds":
            values = payload.get(key)
            ui_state[key] = [str(item) for item in values] if isinstance(values, list) else []
        elif key == "planSelectionMode":
            ui_state[key] = bool(payload.get(key))
        elif key == "planKindFilter":
            ui_state[key] = _normalize_task_kind(payload.get(key))
        elif key in {"todaySort", "calendarDrawerSort"}:
            sort_value = _safe_text(payload.get(key), "time-asc")
            ui_state[key] = sort_value if sort_value in {"time-asc", "time-desc", "priority-desc", "priority-asc"} else "time-asc"
        elif key in {"calendarYear", "calendarMonth"}:
            ui_state[key] = _safe_int(payload.get(key), 0)
        else:
            ui_state[key] = payload.get(key)

    templates: list[dict[str, Any]] = []
    templates_by_id: dict[str, dict[str, Any]] = {}
    raw_templates = payload.get("templates")
    if isinstance(raw_templates, list):
        for raw_template in raw_templates:
            normalized_template = _normalize_task_template_payload(raw_template, fallback_now=now)
            if normalized_template is None:
                continue
            template_id = normalized_template["id"]
            if template_id not in templates_by_id:
                templates.append(normalized_template)
            templates_by_id[template_id] = normalized_template
    templates = [templates_by_id[item["id"]] for item in templates]

    plans: list[tuple[dict[str, Any], dict[str, str]]] = []
    plans_by_id: dict[str, tuple[dict[str, Any], dict[str, str]]] = {}
    raw_plans = payload.get("plans")
    if isinstance(raw_plans, list):
        for raw_plan in raw_plans:
            normalized = _normalize_task_plan_payload(raw_plan, fallback_now=now)
            if normalized is None:
                continue
            plan, progress_map = normalized
            plan_id = plan["id"]
            if plan_id not in plans_by_id:
                plans.append((plan, progress_map))
            plans_by_id[plan_id] = (plan, progress_map)
    plans = [plans_by_id[item[0]["id"]] for item in plans]
    return ui_state, templates, plans


def build_session_title(message: str) -> str:
    normalized = " ".join((message or "").split())
    if not normalized:
        return "新的阅读会话"
    return normalized[:40]


class InMemoryChatRepository(ChatRepository):
    def __init__(
        self,
        *,
        default_user: UserRecord | None = None,
    ) -> None:
        self.default_user = default_user or UserRecord(
            id="default-user",
            username="default",
            display_name="默认用户",
        )
        self._users: dict[str, UserRecord] = {self.default_user.id: self.default_user}
        self._auth_accounts: dict[str, UserAuthAccountRecord] = {}
        self._user_settings: dict[str, UserSettingsRecord] = {}
        self._task_center_states: dict[str, TaskCenterStateRecord] = {}
        self._task_templates: dict[str, dict[str, dict[str, Any]]] = {}
        self._task_plans: dict[str, dict[str, dict[str, Any]]] = {}
        self._task_plan_progress: dict[str, dict[tuple[str, str], str]] = {}
        self._daily_record_selected_date: dict[str, str] = {}
        self._daily_records: dict[str, dict[str, dict[str, Any]]] = {}
        self._daily_record_created_at: dict[str, datetime] = {}
        self._daily_record_updated_at: dict[str, datetime] = {}
        self._sessions: dict[str, ChatSessionRecord] = {}
        self._deleted_sessions: dict[str, datetime] = {}
        self._messages: dict[str, list[ChatMessageRecord]] = {}
        self._lock = RLock()
        logger.info("初始化内存聊天仓储：默认用户：%s", self.default_user.id)

    def get_default_user(self) -> UserRecord:
        return self.default_user

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        with self._lock:
            return self._users.get(user_id)

    def get_auth_account_by_email(self, *, email: str) -> UserAuthAccountRecord | None:
        normalized = (email or "").strip().lower()
        with self._lock:
            return self._auth_accounts.get(normalized)

    def get_auth_account_by_user_id(self, *, user_id: str) -> UserAuthAccountRecord | None:
        with self._lock:
            for record in self._auth_accounts.values():
                if record.user_id == user_id:
                    return record
        return None

    def create_user_account(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
    ) -> UserRecord:
        normalized = (email or "").strip().lower()
        with self._lock:
            if normalized in self._auth_accounts:
                raise ValueError("email already registered")
            user = UserRecord(
                id=f"user-{uuid4().hex}",
                username=normalized,
                display_name=display_name,
                avatar_url=None,
            )
            now = utcnow()
            self._users[user.id] = user
            self._auth_accounts[normalized] = UserAuthAccountRecord(
                user_id=user.id,
                email=normalized,
                password_hash=password_hash,
                created_at=now,
                updated_at=now,
            )
            return user

    def upsert_session(
        self,
        *,
        session_id: str,
        user_id: str,
        title: str,
        book_title: str | None,
        author: str | None,
    ) -> ChatSessionRecord:
        now = utcnow()
        with self._lock:
            existing = self._sessions.get(session_id)
            if existing:
                record = ChatSessionRecord(
                    id=existing.id,
                    user_id=existing.user_id,
                    title=existing.title or title,
                    book_title=book_title or existing.book_title,
                    author=author or existing.author,
                    created_at=existing.created_at,
                    updated_at=now,
                    last_message_at=existing.last_message_at,
                    message_count=len(self._messages.get(session_id, [])),
                )
            else:
                record = ChatSessionRecord(
                    id=session_id,
                    user_id=user_id,
                    title=title,
                    book_title=book_title,
                    author=author,
                    created_at=now,
                    updated_at=now,
                    last_message_at=None,
                    message_count=0,
                )
            self._sessions[session_id] = record
            return record

    def append_message(
        self,
        *,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        created_at: datetime | None = None,
        mode: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        duration_ms: int = 0,
    ) -> ChatMessageRecord:
        created_at = created_at or utcnow()
        with self._lock:
            record = ChatMessageRecord(
                id=uuid4().hex,
                session_id=session_id,
                user_id=user_id,
                role=role,
                content=content,
                created_at=created_at,
                mode=mode,
                prompt_tokens=max(0, int(prompt_tokens or 0)),
                completion_tokens=max(0, int(completion_tokens or 0)),
                total_tokens=max(0, int(total_tokens or 0)),
                duration_ms=max(0, int(duration_ms or 0)),
            )
            self._messages.setdefault(session_id, []).append(record)
            session = self._sessions.get(session_id)
            if session:
                self._sessions[session_id] = ChatSessionRecord(
                    id=session.id,
                    user_id=session.user_id,
                    title=session.title,
                    book_title=session.book_title,
                    author=session.author,
                    created_at=session.created_at,
                    updated_at=created_at,
                    last_message_at=created_at,
                    message_count=len(self._messages[session_id]),
                )
            return record

    def list_sessions(self, *, user_id: str) -> list[ChatSessionRecord]:
        with self._lock:
            rows = [
                item
                for item in self._sessions.values()
                if item.user_id == user_id and item.id not in self._deleted_sessions
            ]
        return sorted(rows, key=lambda item: item.last_message_at or item.updated_at, reverse=True)

    def soft_delete_session(self, *, session_id: str, user_id: str) -> bool:
        """Mark a session hidden for the user while leaving messages untouched."""
        with self._lock:
            session = self._sessions.get(session_id)
            if not session or session.user_id != user_id:
                return False
            self._deleted_sessions[session_id] = utcnow()
            logger.info("内存会话假删除：用户：%s 会话：%s", user_id, session_id)
            return True

    def list_messages(self, *, session_id: str, user_id: str | None = None) -> list[ChatMessageRecord]:
        with self._lock:
            rows = list(self._messages.get(session_id, []))
            session = self._sessions.get(session_id)
        if user_id and (not session or session.user_id != user_id):
            return []
        return sorted(rows, key=lambda item: item.created_at)

    def list_recent_messages(self, *, session_id: str, limit: int = 12) -> list[ChatMessageRecord]:
        rows = self.list_messages(session_id=session_id)
        return rows[-limit:]

    def list_users(self) -> list[UserRecord]:
        with self._lock:
            return sorted(self._users.values(), key=lambda item: item.username)

    def update_user_profile(
        self,
        *,
        user_id: str,
        display_name: str,
        avatar_url: str | None = None,
    ) -> UserRecord:
        with self._lock:
            existing = self._users.get(user_id)
            if existing is None:
                raise ValueError("user not found")
            updated = UserRecord(
                id=existing.id,
                username=existing.username,
                display_name=display_name,
                avatar_url=avatar_url if avatar_url is not None else existing.avatar_url,
            )
            self._users[user_id] = updated
            if user_id == self.default_user.id:
                self.default_user = updated
            return updated

    def get_user_settings(self, *, user_id: str) -> UserSettingsRecord | None:
        with self._lock:
            return self._user_settings.get(user_id)

    def upsert_user_settings(
        self,
        *,
        user_id: str,
        llm_provider: str | None,
        llm_model: str | None,
        llm_base_url: str | None,
        llm_api_key_encrypted: str | None,
        llm_temperature: float | None,
        llm_max_tokens: int | None,
        language_preference: str,
        theme_preference: str,
        notifications_enabled: bool,
        daily_reminder_enabled: bool,
    ) -> UserSettingsRecord:
        with self._lock:
            if user_id not in self._users:
                raise ValueError("user not found")
            now = utcnow()
            existing = self._user_settings.get(user_id)
            record = UserSettingsRecord(
                user_id=user_id,
                llm_provider=llm_provider,
                llm_model=llm_model,
                llm_base_url=llm_base_url,
                llm_api_key_encrypted=llm_api_key_encrypted,
                llm_temperature=llm_temperature,
                llm_max_tokens=llm_max_tokens,
                language_preference=language_preference,
                theme_preference=theme_preference,
                notifications_enabled=notifications_enabled,
                daily_reminder_enabled=daily_reminder_enabled,
                created_at=existing.created_at if existing else now,
                updated_at=now,
            )
            self._user_settings[user_id] = record
            return record

    def deactivate_user(self, *, user_id: str) -> bool:
        with self._lock:
            existing = self._users.get(user_id)
            if existing is None or user_id == self.default_user.id:
                return False
            self._users.pop(user_id, None)
            expired_emails = [
                email
                for email, account in self._auth_accounts.items()
                if account.user_id == user_id
            ]
            for email in expired_emails:
                self._auth_accounts.pop(email, None)
            self._user_settings.pop(user_id, None)
            self._task_center_states.pop(user_id, None)
            self._task_templates.pop(user_id, None)
            self._task_plans.pop(user_id, None)
            self._task_plan_progress.pop(user_id, None)
            self._daily_record_selected_date.pop(user_id, None)
            self._daily_records.pop(user_id, None)
            self._daily_record_created_at.pop(user_id, None)
            self._daily_record_updated_at.pop(user_id, None)
            for session_id, session in list(self._sessions.items()):
                if session.user_id == user_id:
                    self._deleted_sessions[session_id] = utcnow()
            return True

    def get_task_center_state(self, *, user_id: str) -> TaskCenterStateRecord | None:
        with self._lock:
            ui_record = self._task_center_states.get(user_id)
            templates = list(self._task_templates.get(user_id, {}).values())
            plans = list(self._task_plans.get(user_id, {}).values())
            progress_rows = self._task_plan_progress.get(user_id, {})
            if ui_record is None and not templates and not plans:
                return None
            progress_by_plan: dict[str, dict[str, str]] = {}
            for (plan_id, day_key), status in progress_rows.items():
                progress_by_plan.setdefault(plan_id, {})[day_key] = status
            state = copy.deepcopy(ui_record.state) if ui_record else {}
            state["templates"] = [copy.deepcopy(item) for item in templates]
            state["plans"] = []
            for plan in plans:
                plan_copy = copy.deepcopy(plan)
                plan_copy["progressByDate"] = progress_by_plan.get(plan_copy["id"], {})
                state["plans"].append(plan_copy)
            if ui_record:
                created_at = ui_record.created_at
                updated_at = ui_record.updated_at
            else:
                now = utcnow()
                created_at = now
                updated_at = now
            return TaskCenterStateRecord(
                user_id=user_id,
                state=state,
                created_at=created_at,
                updated_at=updated_at,
            )

    def upsert_task_center_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> TaskCenterStateRecord:
        ui_state, templates, plans = _normalize_task_center_payload(state)
        with self._lock:
            now = utcnow()
            existing = self._task_center_states.get(user_id)
            record = TaskCenterStateRecord(
                user_id=user_id,
                state=copy.deepcopy(ui_state),
                created_at=existing.created_at if existing else now,
                updated_at=now,
            )
            self._task_center_states[user_id] = record
            self._task_templates[user_id] = {item["id"]: copy.deepcopy(item) for item in templates}
            plan_rows: dict[str, dict[str, Any]] = {}
            progress_rows: dict[tuple[str, str], str] = {}
            for plan, progress_map in plans:
                plan_rows[plan["id"]] = copy.deepcopy(plan)
                for day_key, status in progress_map.items():
                    progress_rows[(plan["id"], day_key)] = status
            self._task_plans[user_id] = plan_rows
            self._task_plan_progress[user_id] = progress_rows
        saved = self.get_task_center_state(user_id=user_id)
        if saved is None:
            raise ValueError("task center state not found after save")
        return saved

    def get_daily_record_state(self, *, user_id: str) -> DailyRecordStateRecord | None:
        with self._lock:
            selected_date = self._daily_record_selected_date.get(user_id, "")
            records = copy.deepcopy(self._daily_records.get(user_id, {}))
            if not selected_date and not records:
                return None
            state: dict[str, Any] = {}
            if selected_date:
                state["dailyRecordDate"] = selected_date
            if records:
                state["dailyRecords"] = records
            created_at = self._daily_record_created_at.get(user_id) or utcnow()
            updated_at = self._daily_record_updated_at.get(user_id) or created_at
            return DailyRecordStateRecord(
                user_id=user_id,
                state=state,
                created_at=created_at,
                updated_at=updated_at,
            )

    def upsert_daily_record_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> DailyRecordStateRecord:
        _, selected_date, records = _extract_daily_record_payload(state)
        with self._lock:
            now = utcnow()
            if selected_date:
                self._daily_record_selected_date[user_id] = selected_date
            else:
                self._daily_record_selected_date.pop(user_id, None)
            self._daily_records[user_id] = copy.deepcopy(records)
            if user_id not in self._daily_record_created_at:
                self._daily_record_created_at[user_id] = now
            self._daily_record_updated_at[user_id] = now
        saved = self.get_daily_record_state(user_id=user_id)
        if saved is None:
            return DailyRecordStateRecord(user_id=user_id, state={}, created_at=now, updated_at=now)
        return saved

    def list_admin_user_summaries(self) -> list[AdminUserSummaryRecord]:
        with self._lock:
            users = list(self._users.values())
            sessions = list(self._sessions.values())
            messages_by_session = {
                session_id: list(rows)
                for session_id, rows in self._messages.items()
            }

        summaries: list[AdminUserSummaryRecord] = []
        for user in users:
            user_sessions = [item for item in sessions if item.user_id == user.id]
            has_auth_account = any(account.user_id == user.id for account in self._auth_accounts.values())
            if user.id == self.default_user.id and not user_sessions and not has_auth_account:
                continue
            user_messages = [
                message
                for session in user_sessions
                for message in messages_by_session.get(session.id, [])
            ]
            assistant_messages = [message for message in user_messages if message.role == "assistant"]
            duration_rows = [message.duration_ms for message in assistant_messages if message.duration_ms > 0]
            last_message_at = max((message.created_at for message in user_messages), default=None)
            summaries.append(
                AdminUserSummaryRecord(
                    id=user.id,
                    username=user.username,
                    display_name=user.display_name,
                    session_count=len(user_sessions),
                    message_count=len(user_messages),
                    turn_count=len(assistant_messages),
                    total_tokens=sum(message.total_tokens for message in assistant_messages),
                    avg_duration_ms=int(sum(duration_rows) / len(duration_rows)) if duration_rows else 0,
                    last_message_at=last_message_at,
                )
            )
        return sorted(summaries, key=lambda item: item.last_message_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    def list_admin_sessions(self, *, user_id: str) -> list[AdminSessionSummaryRecord]:
        sessions = self.list_sessions(user_id=user_id)
        rows: list[AdminSessionSummaryRecord] = []
        for session in sessions:
            messages = self.list_messages(session_id=session.id)
            assistant_messages = [message for message in messages if message.role == "assistant"]
            duration_rows = [message.duration_ms for message in assistant_messages if message.duration_ms > 0]
            rows.append(
                AdminSessionSummaryRecord(
                    id=session.id,
                    user_id=session.user_id,
                    title=session.title,
                    book_title=session.book_title,
                    author=session.author,
                    created_at=session.created_at,
                    updated_at=session.updated_at,
                    last_message_at=session.last_message_at,
                    message_count=len(messages),
                    turn_count=len(assistant_messages),
                    total_tokens=sum(message.total_tokens for message in assistant_messages),
                    avg_duration_ms=int(sum(duration_rows) / len(duration_rows)) if duration_rows else 0,
                )
            )
        return rows

    def list_session_turns(self, *, session_id: str) -> list[ChatTurnRecord]:
        messages = self.list_messages(session_id=session_id)
        turns: list[ChatTurnRecord] = []
        pending_user: ChatMessageRecord | None = None
        for message in messages:
            if message.role == "user":
                pending_user = message
                continue
            if message.role != "assistant" or pending_user is None:
                continue
            turns.append(
                ChatTurnRecord(
                    session_id=session_id,
                    turn_index=len(turns) + 1,
                    user_message=pending_user,
                    assistant_message=message,
                    mode=message.mode or pending_user.mode,
                    prompt_tokens=message.prompt_tokens,
                    completion_tokens=message.completion_tokens,
                    total_tokens=message.total_tokens,
                    duration_ms=message.duration_ms,
                    created_at=message.created_at,
                )
            )
            pending_user = None
        return turns


class MySQLChatRepository(ChatRepository):
    def __init__(self, config: dict[str, Any]) -> None:
        mysql = config.get("mysql", {})
        self.host = str(mysql.get("host") or "127.0.0.1")
        self.port = int(mysql.get("port") or 3306)
        self.username = str(mysql.get("username") or "root")
        self.password = str(mysql.get("password") or "")
        self.database = str(mysql.get("database") or "reading_growth")
        self.charset = str(mysql.get("charset") or "utf8mb4")
        self.auto_create_database = bool(mysql.get("auto_create_database", True))
        self.auto_create_tables = bool(mysql.get("auto_create_tables", True))
        self.default_user = UserRecord(
            id=str(mysql.get("default_user_id") or "default-user"),
            username=str(mysql.get("default_username") or "default"),
            display_name=str(mysql.get("default_display_name") or "默认用户"),
        )
        self._initialized = False
        self._lock = RLock()
        logger.info(
            "初始化 MySQL 聊天仓储配置：%s:%d/%s 默认用户：%s",
            self.host,
            self.port,
            self.database,
            self.default_user.id,
        )

    def _import_pymysql(self):
        try:
            import pymysql
            import pymysql.cursors
        except ImportError as exc:  # pragma: no cover - runtime dependency check
            raise RuntimeError("MySQL chat repository requires `pymysql`. Please install project dependencies.") from exc
        return pymysql

    def _connect(self, *, database: str | None = None):
        pymysql = self._import_pymysql()
        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            database=database,
            charset=self.charset,
            autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
        )

    def _initialize(self) -> None:
        with self._lock:
            if self._initialized:
                return
            if self.auto_create_database:
                with self._connect(database=None) as conn:
                    with conn.cursor() as cursor:
                        cursor.execute(
                            f"CREATE DATABASE IF NOT EXISTS `{self.database}` "
                            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                        )
            if self.auto_create_tables:
                with self._connect(database=self.database) as conn:
                    with conn.cursor() as cursor:
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS users (
                              id VARCHAR(64) PRIMARY KEY,
                              username VARCHAR(128) NOT NULL UNIQUE,
                              display_name VARCHAR(128) NOT NULL,
                              avatar_url VARCHAR(1024) NULL,
                              timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Shanghai',
                              locale VARCHAR(32) NOT NULL DEFAULT 'zh-CN',
                              is_active TINYINT(1) NOT NULL DEFAULT 1,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_auth_accounts (
                              user_id VARCHAR(64) PRIMARY KEY,
                              email VARCHAR(255) NOT NULL UNIQUE,
                              password_hash VARCHAR(255) NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              is_active TINYINT(1) NOT NULL DEFAULT 1,
                              CONSTRAINT fk_user_auth_accounts_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_settings (
                              user_id VARCHAR(64) PRIMARY KEY,
                              llm_provider VARCHAR(64) NULL,
                              llm_model VARCHAR(255) NULL,
                              llm_base_url VARCHAR(512) NULL,
                              llm_api_key_encrypted TEXT NULL,
                              llm_temperature DECIMAL(4,2) NULL,
                              llm_max_tokens INT NULL,
                              language_preference VARCHAR(32) NOT NULL DEFAULT 'zh-CN',
                              theme_preference VARCHAR(32) NOT NULL DEFAULT 'system',
                              notifications_enabled TINYINT(1) NOT NULL DEFAULT 1,
                              daily_reminder_enabled TINYINT(1) NOT NULL DEFAULT 0,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              CONSTRAINT fk_user_settings_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS chat_sessions (
                              id VARCHAR(128) PRIMARY KEY,
                              user_id VARCHAR(64) NOT NULL,
                              title VARCHAR(255) NOT NULL,
                              book_title VARCHAR(255) NULL,
                              author VARCHAR(255) NULL,
                              is_deleted TINYINT(1) NOT NULL DEFAULT 0,
                              deleted_at DATETIME(6) NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              last_message_at DATETIME(6) NULL,
                              INDEX idx_chat_sessions_user_updated (user_id, updated_at),
                              CONSTRAINT fk_chat_sessions_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS chat_messages (
                              id VARCHAR(64) PRIMARY KEY,
                              session_id VARCHAR(128) NOT NULL,
                              user_id VARCHAR(128) NOT NULL,
                              role VARCHAR(32) NOT NULL,
                              content MEDIUMTEXT NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              mode VARCHAR(64) NULL,
                              prompt_tokens INT NOT NULL DEFAULT 0,
                              completion_tokens INT NOT NULL DEFAULT 0,
                              total_tokens INT NOT NULL DEFAULT 0,
                              duration_ms INT NOT NULL DEFAULT 0,
                              INDEX idx_chat_messages_session_time (session_id, created_at),
                              INDEX idx_chat_messages_user_time (user_id, created_at),
                              CONSTRAINT fk_chat_messages_session FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_task_center_states (
                              user_id VARCHAR(64) PRIMARY KEY,
                              state_json LONGTEXT NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              CONSTRAINT fk_user_task_center_states_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_task_templates (
                              user_id VARCHAR(64) NOT NULL,
                              id VARCHAR(64) NOT NULL,
                              title VARCHAR(255) NOT NULL,
                              priority VARCHAR(16) NOT NULL,
                              duration INT NOT NULL,
                              tag VARCHAR(64) NOT NULL,
                              color VARCHAR(16) NOT NULL,
                              icon VARCHAR(64) NOT NULL,
                              note TEXT NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              PRIMARY KEY (user_id, id),
                              INDEX idx_user_task_templates_user_updated (user_id, updated_at),
                              CONSTRAINT fk_user_task_templates_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_task_plans (
                              user_id VARCHAR(64) NOT NULL,
                              id VARCHAR(64) NOT NULL,
                              template_id VARCHAR(64) NULL,
                              title VARCHAR(255) NOT NULL,
                              kind VARCHAR(16) NOT NULL DEFAULT 'task',
                              start_at DATETIME(6) NOT NULL,
                              cycle VARCHAR(16) NOT NULL,
                              priority VARCHAR(16) NOT NULL,
                              duration INT NOT NULL,
                              color VARCHAR(16) NOT NULL,
                              icon VARCHAR(64) NOT NULL,
                              note TEXT NULL,
                              tag VARCHAR(64) NOT NULL,
                              is_deleted TINYINT(1) NOT NULL DEFAULT 0,
                              deleted_at DATETIME(6) NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              PRIMARY KEY (user_id, id),
                              INDEX idx_user_task_plans_user_start (user_id, start_at),
                              INDEX idx_user_task_plans_user_updated (user_id, updated_at),
                              CONSTRAINT fk_user_task_plans_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_task_plan_progress (
                              user_id VARCHAR(64) NOT NULL,
                              plan_id VARCHAR(64) NOT NULL,
                              day_key VARCHAR(16) NOT NULL,
                              status VARCHAR(16) NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              PRIMARY KEY (user_id, plan_id, day_key),
                              INDEX idx_user_task_plan_progress_day (user_id, day_key),
                              CONSTRAINT fk_user_task_plan_progress_user FOREIGN KEY (user_id) REFERENCES users(id),
                              CONSTRAINT fk_user_task_plan_progress_plan FOREIGN KEY (user_id, plan_id) REFERENCES user_task_plans(user_id, id) ON DELETE CASCADE
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_daily_record_preferences (
                              user_id VARCHAR(64) PRIMARY KEY,
                              selected_date VARCHAR(16) NOT NULL DEFAULT '',
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              CONSTRAINT fk_user_daily_record_preferences_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS user_daily_records (
                              user_id VARCHAR(64) NOT NULL,
                              day_key VARCHAR(16) NOT NULL,
                              mood VARCHAR(64) NOT NULL DEFAULT '',
                              energy VARCHAR(64) NOT NULL DEFAULT '',
                              focus VARCHAR(64) NOT NULL DEFAULT '',
                              completion VARCHAR(64) NOT NULL DEFAULT '',
                              status_summary TEXT NULL,
                              journal_happened MEDIUMTEXT NULL,
                              journal_thoughts MEDIUMTEXT NULL,
                              insight_content MEDIUMTEXT NULL,
                              insight_updated_at DATETIME(6) NULL,
                              insight_prompt_version VARCHAR(64) NULL,
                              created_at DATETIME(6) NOT NULL,
                              updated_at DATETIME(6) NOT NULL,
                              PRIMARY KEY (user_id, day_key),
                              INDEX idx_user_daily_records_user_updated (user_id, updated_at),
                              CONSTRAINT fk_user_daily_records_user FOREIGN KEY (user_id) REFERENCES users(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                self._ensure_chat_message_columns()
                self._ensure_chat_session_columns()
                self._ensure_user_columns()
                self._ensure_task_plan_columns()
            self._initialized = True
        self._ensure_default_user()

    def _ensure_user_columns(self) -> None:
        columns = {
            "avatar_url": "VARCHAR(1024) NULL",
        }
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COLUMN_NAME
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'users'
                    """,
                    (self.database,),
                )
                existing = {row["COLUMN_NAME"] for row in cursor.fetchall()}
                for column, definition in columns.items():
                    if column not in existing:
                        cursor.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")

    def _ensure_chat_session_columns(self) -> None:
        columns = {
            "is_deleted": "TINYINT(1) NOT NULL DEFAULT 0",
            "deleted_at": "DATETIME(6) NULL",
        }
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COLUMN_NAME
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'chat_sessions'
                    """,
                    (self.database,),
                )
                existing = {row["COLUMN_NAME"] for row in cursor.fetchall()}
                for column, definition in columns.items():
                    if column not in existing:
                        cursor.execute(f"ALTER TABLE chat_sessions ADD COLUMN {column} {definition}")

    def _ensure_task_plan_columns(self) -> None:
        columns = {
            "kind": "VARCHAR(16) NOT NULL DEFAULT 'task'",
        }
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COLUMN_NAME
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'user_task_plans'
                    """,
                    (self.database,),
                )
                existing = {row["COLUMN_NAME"] for row in cursor.fetchall()}
                for column, definition in columns.items():
                    if column not in existing:
                        cursor.execute(f"ALTER TABLE user_task_plans ADD COLUMN {column} {definition}")

    def _ensure_chat_message_columns(self) -> None:
        columns = {
            "mode": "VARCHAR(64) NULL",
            "prompt_tokens": "INT NOT NULL DEFAULT 0",
            "completion_tokens": "INT NOT NULL DEFAULT 0",
            "total_tokens": "INT NOT NULL DEFAULT 0",
            "duration_ms": "INT NOT NULL DEFAULT 0",
        }
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COLUMN_NAME
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'chat_messages'
                    """,
                    (self.database,),
                )
                existing = {row["COLUMN_NAME"] for row in cursor.fetchall()}
                for column, definition in columns.items():
                    if column not in existing:
                        cursor.execute(f"ALTER TABLE chat_messages ADD COLUMN {column} {definition}")

    def _ensure_default_user(self) -> None:
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (id, username, display_name, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      username = VALUES(username),
                      display_name = VALUES(display_name),
                      updated_at = VALUES(updated_at)
                    """,
                    (
                        self.default_user.id,
                        self.default_user.username,
                        self.default_user.display_name,
                        now,
                        now,
                    ),
                )

    @staticmethod
    def _as_aware(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo:
            return value
        return value.replace(tzinfo=timezone.utc)

    @staticmethod
    def _as_naive_utc(value: datetime | None, fallback: datetime) -> datetime:
        if value is None:
            return fallback.astimezone(timezone.utc).replace(tzinfo=None)
        aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return aware.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _iso_from_db_datetime(value: datetime | None, fallback: datetime) -> str:
        aware = MySQLChatRepository._as_aware(value) or fallback
        return _format_iso_utc(aware)

    @staticmethod
    def _task_start_from_db_datetime(value: datetime | None, fallback: datetime) -> str:
        aware = MySQLChatRepository._as_aware(value) or fallback
        return _format_local_wall_time(aware)

    def get_default_user(self) -> UserRecord:
        self._initialize()
        return self.default_user

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, username, display_name, avatar_url
                    FROM users
                    WHERE id = %s AND is_active = 1
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()
        if not row:
            return None
        return UserRecord(
            id=row["id"],
            username=row["username"],
            display_name=row["display_name"],
            avatar_url=row.get("avatar_url"),
        )

    def get_auth_account_by_email(self, *, email: str) -> UserAuthAccountRecord | None:
        self._initialize()
        normalized = (email or "").strip().lower()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_id, email, password_hash, created_at, updated_at
                    FROM user_auth_accounts
                    WHERE email = %s AND is_active = 1
                    """,
                    (normalized,),
                )
                row = cursor.fetchone()
        if not row:
            return None
        return UserAuthAccountRecord(
            user_id=row["user_id"],
            email=row["email"],
            password_hash=row["password_hash"],
            created_at=self._as_aware(row["created_at"]) or utcnow(),
            updated_at=self._as_aware(row["updated_at"]) or utcnow(),
        )

    def get_auth_account_by_user_id(self, *, user_id: str) -> UserAuthAccountRecord | None:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_id, email, password_hash, created_at, updated_at
                    FROM user_auth_accounts
                    WHERE user_id = %s AND is_active = 1
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()
        if not row:
            return None
        return UserAuthAccountRecord(
            user_id=row["user_id"],
            email=row["email"],
            password_hash=row["password_hash"],
            created_at=self._as_aware(row["created_at"]) or utcnow(),
            updated_at=self._as_aware(row["updated_at"]) or utcnow(),
        )

    def create_user_account(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
    ) -> UserRecord:
        self._initialize()
        normalized = (email or "").strip().lower()
        if self.get_auth_account_by_email(email=normalized):
            raise ValueError("email already registered")

        # 用户主记录和认证记录需要共用同一个 user_id，先在 Python 侧一次性生成。
        user = UserRecord(
            id=f"user-{uuid4().hex}",
            username=normalized,
            display_name=display_name,
            avatar_url=None,
        )
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (id, username, display_name, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (user.id, user.username, user.display_name, now, now),
                )
                try:
                    cursor.execute(
                        """
                        INSERT INTO user_auth_accounts (user_id, email, password_hash, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (user.id, normalized, password_hash, now, now),
                    )
                except Exception:
                    cursor.execute("DELETE FROM users WHERE id = %s", (user.id,))
                    raise
        return user

    def upsert_session(
        self,
        *,
        session_id: str,
        user_id: str,
        title: str,
        book_title: str | None,
        author: str | None,
    ) -> ChatSessionRecord:
        self._initialize()
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO chat_sessions (id, user_id, title, book_title, author, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      book_title = COALESCE(VALUES(book_title), book_title),
                      author = COALESCE(VALUES(author), author),
                      is_deleted = 0,
                      deleted_at = NULL,
                      updated_at = VALUES(updated_at)
                    """,
                    (session_id, user_id, title, book_title, author, now, now),
                )
        sessions = [item for item in self.list_sessions(user_id=user_id) if item.id == session_id]
        return sessions[0]

    def append_message(
        self,
        *,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        created_at: datetime | None = None,
        mode: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        duration_ms: int = 0,
    ) -> ChatMessageRecord:
        self._initialize()
        created_at = created_at or utcnow()
        db_created_at = created_at.replace(tzinfo=None)
        record_id = uuid4().hex
        prompt_tokens = max(0, int(prompt_tokens or 0))
        completion_tokens = max(0, int(completion_tokens or 0))
        total_tokens = max(0, int(total_tokens or 0))
        duration_ms = max(0, int(duration_ms or 0))
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO chat_messages (
                      id, session_id, user_id, role, content, created_at,
                      mode, prompt_tokens, completion_tokens, total_tokens, duration_ms
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record_id,
                        session_id,
                        user_id,
                        role,
                        content,
                        db_created_at,
                        mode,
                        prompt_tokens,
                        completion_tokens,
                        total_tokens,
                        duration_ms,
                    ),
                )
                cursor.execute(
                    """
                    UPDATE chat_sessions
                    SET updated_at = %s, last_message_at = %s
                    WHERE id = %s
                    """,
                    (db_created_at, db_created_at, session_id),
                )
        return ChatMessageRecord(
            id=record_id,
            session_id=session_id,
            user_id=user_id,
            role=role,
            content=content,
            created_at=created_at,
            mode=mode,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            duration_ms=duration_ms,
        )

    def list_sessions(self, *, user_id: str) -> list[ChatSessionRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      s.id,
                      s.user_id,
                      s.title,
                      s.book_title,
                      s.author,
                      s.created_at,
                      s.updated_at,
                      s.last_message_at,
                      COUNT(m.id) AS message_count
                    FROM chat_sessions s
                    LEFT JOIN chat_messages m ON m.session_id = s.id
                    WHERE s.user_id = %s AND s.is_deleted = 0
                    GROUP BY s.id, s.user_id, s.title, s.book_title, s.author, s.created_at, s.updated_at, s.last_message_at
                    ORDER BY COALESCE(s.last_message_at, s.updated_at) DESC
                    """,
                    (user_id,),
                )
                rows = cursor.fetchall()
        return [
            ChatSessionRecord(
                id=row["id"],
                user_id=row["user_id"],
                title=row["title"],
                book_title=row.get("book_title"),
                author=row.get("author"),
                created_at=self._as_aware(row["created_at"]) or utcnow(),
                updated_at=self._as_aware(row["updated_at"]) or utcnow(),
                last_message_at=self._as_aware(row.get("last_message_at")),
                message_count=int(row.get("message_count") or 0),
            )
            for row in rows
        ]

    def soft_delete_session(self, *, session_id: str, user_id: str) -> bool:
        self._initialize()
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE chat_sessions
                    SET is_deleted = 1, deleted_at = %s, updated_at = %s
                    WHERE id = %s AND user_id = %s AND is_deleted = 0
                    """,
                    (now, now, session_id, user_id),
                )
                deleted = cursor.rowcount > 0
        logger.info("MySQL 会话假删除：用户：%s 会话：%s 成功：%s", user_id, session_id, deleted)
        return deleted

    def list_messages(self, *, session_id: str, user_id: str | None = None) -> list[ChatMessageRecord]:
        self._initialize()
        if user_id:
            session_ids = {item.id for item in self.list_sessions(user_id=user_id)}
            if session_id not in session_ids:
                return []
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      id, session_id, user_id, role, content, created_at,
                      mode, prompt_tokens, completion_tokens, total_tokens, duration_ms
                    FROM chat_messages
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
                    (session_id,),
                )
                rows = cursor.fetchall()
        return [
            ChatMessageRecord(
                id=row["id"],
                session_id=row["session_id"],
                user_id=row["user_id"],
                role=row["role"],
                content=row["content"],
                created_at=self._as_aware(row["created_at"]) or utcnow(),
                mode=row.get("mode"),
                prompt_tokens=int(row.get("prompt_tokens") or 0),
                completion_tokens=int(row.get("completion_tokens") or 0),
                total_tokens=int(row.get("total_tokens") or 0),
                duration_ms=int(row.get("duration_ms") or 0),
            )
            for row in rows
        ]

    def list_recent_messages(self, *, session_id: str, limit: int = 12) -> list[ChatMessageRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      id, session_id, user_id, role, content, created_at,
                      mode, prompt_tokens, completion_tokens, total_tokens, duration_ms
                    FROM chat_messages
                    WHERE session_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (session_id, int(limit)),
                )
                rows = list(reversed(cursor.fetchall()))
        return [
            ChatMessageRecord(
                id=row["id"],
                session_id=row["session_id"],
                user_id=row["user_id"],
                role=row["role"],
                content=row["content"],
                created_at=self._as_aware(row["created_at"]) or utcnow(),
                mode=row.get("mode"),
                prompt_tokens=int(row.get("prompt_tokens") or 0),
                completion_tokens=int(row.get("completion_tokens") or 0),
                total_tokens=int(row.get("total_tokens") or 0),
                duration_ms=int(row.get("duration_ms") or 0),
            )
            for row in rows
        ]

    def list_users(self) -> list[UserRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, username, display_name, avatar_url
                    FROM users
                    WHERE is_active = 1
                    ORDER BY username ASC
                    """
                )
                rows = cursor.fetchall()
        return [
            UserRecord(
                id=row["id"],
                username=row["username"],
                display_name=row["display_name"],
                avatar_url=row.get("avatar_url"),
            )
            for row in rows
        ]

    def update_user_profile(
        self,
        *,
        user_id: str,
        display_name: str,
        avatar_url: str | None = None,
    ) -> UserRecord:
        self._initialize()
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET display_name = %s,
                        avatar_url = COALESCE(%s, avatar_url),
                        updated_at = %s
                    WHERE id = %s AND is_active = 1
                    """,
                    (display_name, avatar_url, now, user_id),
                )
                if cursor.rowcount <= 0:
                    raise ValueError("user not found")
        user = self.get_user_by_id(user_id)
        if user is None:
            raise ValueError("user not found")
        if user_id == self.default_user.id:
            self.default_user = user
        return user

    def get_user_settings(self, *, user_id: str) -> UserSettingsRecord | None:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      user_id,
                      llm_provider,
                      llm_model,
                      llm_base_url,
                      llm_api_key_encrypted,
                      llm_temperature,
                      llm_max_tokens,
                      language_preference,
                      theme_preference,
                      notifications_enabled,
                      daily_reminder_enabled,
                      created_at,
                      updated_at
                    FROM user_settings
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()
        if not row:
            return None
        return UserSettingsRecord(
            user_id=row["user_id"],
            llm_provider=row.get("llm_provider"),
            llm_model=row.get("llm_model"),
            llm_base_url=row.get("llm_base_url"),
            llm_api_key_encrypted=row.get("llm_api_key_encrypted"),
            llm_temperature=float(row["llm_temperature"]) if row.get("llm_temperature") is not None else None,
            llm_max_tokens=int(row["llm_max_tokens"]) if row.get("llm_max_tokens") is not None else None,
            language_preference=row.get("language_preference") or "zh-CN",
            theme_preference=row.get("theme_preference") or "system",
            notifications_enabled=bool(row.get("notifications_enabled", 1)),
            daily_reminder_enabled=bool(row.get("daily_reminder_enabled", 0)),
            created_at=self._as_aware(row["created_at"]) or utcnow(),
            updated_at=self._as_aware(row["updated_at"]) or utcnow(),
        )

    def upsert_user_settings(
        self,
        *,
        user_id: str,
        llm_provider: str | None,
        llm_model: str | None,
        llm_base_url: str | None,
        llm_api_key_encrypted: str | None,
        llm_temperature: float | None,
        llm_max_tokens: int | None,
        language_preference: str,
        theme_preference: str,
        notifications_enabled: bool,
        daily_reminder_enabled: bool,
    ) -> UserSettingsRecord:
        self._initialize()
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO user_settings (
                      user_id,
                      llm_provider,
                      llm_model,
                      llm_base_url,
                      llm_api_key_encrypted,
                      llm_temperature,
                      llm_max_tokens,
                      language_preference,
                      theme_preference,
                      notifications_enabled,
                      daily_reminder_enabled,
                      created_at,
                      updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      llm_provider = VALUES(llm_provider),
                      llm_model = VALUES(llm_model),
                      llm_base_url = VALUES(llm_base_url),
                      llm_api_key_encrypted = VALUES(llm_api_key_encrypted),
                      llm_temperature = VALUES(llm_temperature),
                      llm_max_tokens = VALUES(llm_max_tokens),
                      language_preference = VALUES(language_preference),
                      theme_preference = VALUES(theme_preference),
                      notifications_enabled = VALUES(notifications_enabled),
                      daily_reminder_enabled = VALUES(daily_reminder_enabled),
                      updated_at = VALUES(updated_at)
                    """,
                    (
                        user_id,
                        llm_provider,
                        llm_model,
                        llm_base_url,
                        llm_api_key_encrypted,
                        llm_temperature,
                        llm_max_tokens,
                        language_preference,
                        theme_preference,
                        1 if notifications_enabled else 0,
                        1 if daily_reminder_enabled else 0,
                        now,
                        now,
                    ),
                )
        settings = self.get_user_settings(user_id=user_id)
        if settings is None:
            raise ValueError("user settings not found after save")
        return settings

    def deactivate_user(self, *, user_id: str) -> bool:
        self._initialize()
        if user_id == self.default_user.id:
            return False
        now = utcnow().replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE users
                    SET is_active = 0, updated_at = %s
                    WHERE id = %s AND is_active = 1
                    """,
                    (now, user_id),
                )
                deactivated = cursor.rowcount > 0
                if not deactivated:
                    return False
                cursor.execute(
                    """
                    UPDATE user_auth_accounts
                    SET is_active = 0, updated_at = %s
                    WHERE user_id = %s AND is_active = 1
                    """,
                    (now, user_id),
                )
                cursor.execute(
                    """
                    UPDATE chat_sessions
                    SET is_deleted = 1, deleted_at = %s, updated_at = %s
                    WHERE user_id = %s AND is_deleted = 0
                    """,
                    (now, now, user_id),
                )
        return True

    def get_task_center_state(self, *, user_id: str) -> TaskCenterStateRecord | None:
        self._initialize()
        raw_state_payload: dict[str, Any] = {}
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_id, state_json, created_at, updated_at
                    FROM user_task_center_states
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                state_row = cursor.fetchone()
                cursor.execute(
                    """
                    SELECT id, title, priority, duration, tag, color, icon, note, created_at, updated_at
                    FROM user_task_templates
                    WHERE user_id = %s
                    ORDER BY created_at ASC, id ASC
                    """,
                    (user_id,),
                )
                template_rows = cursor.fetchall()
                cursor.execute(
                    """
                    SELECT
                      id,
                      template_id,
                      title,
                      kind,
                      start_at,
                      cycle,
                      priority,
                      duration,
                      color,
                      icon,
                      note,
                      tag,
                      is_deleted,
                      deleted_at,
                      created_at,
                      updated_at
                    FROM user_task_plans
                    WHERE user_id = %s
                    ORDER BY created_at ASC, id ASC
                    """,
                    (user_id,),
                )
                plan_rows = cursor.fetchall()
                cursor.execute(
                    """
                    SELECT plan_id, day_key, status
                    FROM user_task_plan_progress
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                progress_rows = cursor.fetchall()
        if state_row:
            try:
                parsed_payload = json.loads(state_row.get("state_json") or "{}")
            except json.JSONDecodeError:
                logger.warning("任务中心状态 JSON 解析失败，回退为空对象：用户：%s", user_id)
                parsed_payload = {}
            if isinstance(parsed_payload, dict):
                raw_state_payload = parsed_payload

        now = utcnow()
        ui_state = {key: raw_state_payload.get(key) for key in _TASK_CENTER_UI_STATE_KEYS if key in raw_state_payload}
        selected_plan_ids = ui_state.get("selectedPlanIds")
        if not isinstance(selected_plan_ids, list):
            ui_state["selectedPlanIds"] = []
        else:
            ui_state["selectedPlanIds"] = [str(item) for item in selected_plan_ids]
        if "planSelectionMode" in ui_state:
            ui_state["planSelectionMode"] = bool(ui_state["planSelectionMode"])
        if "planKindFilter" in ui_state:
            ui_state["planKindFilter"] = _normalize_task_kind(ui_state["planKindFilter"])
        if "todaySort" in ui_state and ui_state["todaySort"] not in {"time-asc", "time-desc", "priority-desc", "priority-asc"}:
            ui_state["todaySort"] = "time-asc"
        if "calendarDrawerSort" in ui_state and ui_state["calendarDrawerSort"] not in {"time-asc", "time-desc", "priority-desc", "priority-asc"}:
            ui_state["calendarDrawerSort"] = "time-asc"
        if "calendarYear" in ui_state:
            ui_state["calendarYear"] = _safe_int(ui_state["calendarYear"], 0)
        if "calendarMonth" in ui_state:
            ui_state["calendarMonth"] = _safe_int(ui_state["calendarMonth"], 0)

        progress_by_plan: dict[str, dict[str, str]] = {}
        for row in progress_rows:
            plan_id = _safe_text(row.get("plan_id"), "")
            day_key = _safe_text(row.get("day_key"), "")
            if not plan_id or not day_key:
                continue
            status = _safe_text(row.get("status"), "todo")
            progress_by_plan.setdefault(plan_id, {})[day_key] = status

        templates: list[dict[str, Any]] = []
        for row in template_rows:
            templates.append(
                {
                    "id": str(row["id"]),
                    "title": _safe_text(row.get("title"), "未命名模板"),
                    "priority": _safe_text(row.get("priority"), "medium"),
                    "duration": max(5, _safe_int(row.get("duration"), 30)),
                    "tag": _safe_text(row.get("tag"), "未分类"),
                    "color": _safe_text(row.get("color"), "#5f79d6"),
                    "icon": _safe_text(row.get("icon"), "menu_book"),
                    "note": _safe_text(row.get("note"), ""),
                    "createdAt": self._iso_from_db_datetime(row.get("created_at"), now),
                    "updatedAt": self._iso_from_db_datetime(row.get("updated_at"), now),
                }
            )

        plans: list[dict[str, Any]] = []
        for row in plan_rows:
            plan_id = str(row["id"])
            deleted_at = row.get("deleted_at")
            kind = _normalize_task_kind(row.get("kind"))
            raw_progress = progress_by_plan.get(plan_id, {})
            normalized_progress = {day: _normalize_task_status(status, kind=kind) for day, status in raw_progress.items()}
            plans.append(
                {
                    "id": plan_id,
                    "templateId": _safe_text(row.get("template_id"), ""),
                    "title": _safe_text(row.get("title"), "未命名计划"),
                    "startAt": self._task_start_from_db_datetime(row.get("start_at"), now),
                    "kind": kind,
                    "cycle": _safe_text(row.get("cycle"), "once"),
                    "priority": _safe_text(row.get("priority"), "medium"),
                    "duration": _normalize_task_duration(row.get("duration"), kind=kind),
                    "color": _safe_text(row.get("color"), "#5f79d6"),
                    "icon": _safe_text(row.get("icon"), "menu_book"),
                    "note": _safe_text(row.get("note"), ""),
                    "tag": _safe_text(row.get("tag"), "未分类"),
                    "progressByDate": normalized_progress,
                    "createdAt": self._iso_from_db_datetime(row.get("created_at"), now),
                    "updatedAt": self._iso_from_db_datetime(row.get("updated_at"), now),
                    "isDeleted": bool(row.get("is_deleted")),
                    "deletedAt": self._iso_from_db_datetime(deleted_at, now) if deleted_at else None,
                }
            )

        # 兼容历史 JSON 存储：关系表为空时回退到旧字段，避免线上存量数据丢失展示。
        if not templates:
            legacy_templates = raw_state_payload.get("templates")
            if isinstance(legacy_templates, list):
                for item in legacy_templates:
                    normalized = _normalize_task_template_payload(item, fallback_now=now)
                    if normalized is not None:
                        templates.append(normalized)
        if not plans:
            legacy_plans = raw_state_payload.get("plans")
            if isinstance(legacy_plans, list):
                for item in legacy_plans:
                    normalized = _normalize_task_plan_payload(item, fallback_now=now)
                    if normalized is None:
                        continue
                    plan_payload, progress_map = normalized
                    plan_payload["progressByDate"] = progress_map
                    plans.append(plan_payload)

        if state_row is None and not templates and not plans:
            return None

        ui_state["templates"] = templates
        ui_state["plans"] = plans
        created_at = self._as_aware(state_row.get("created_at")) if state_row else None
        updated_at = self._as_aware(state_row.get("updated_at")) if state_row else None
        created_candidates: list[datetime] = [value for value in (created_at,) if value is not None]
        updated_candidates: list[datetime] = [value for value in (updated_at,) if value is not None]
        for row in template_rows:
            created_candidates.append(self._as_aware(row.get("created_at")) or now)
            updated_candidates.append(self._as_aware(row.get("updated_at")) or now)
        for row in plan_rows:
            created_candidates.append(self._as_aware(row.get("created_at")) or now)
            updated_candidates.append(self._as_aware(row.get("updated_at")) or now)
        for plan in plans:
            legacy_created = _parse_iso_datetime(plan.get("createdAt"))
            if legacy_created:
                created_candidates.append(legacy_created)
            legacy_updated = _parse_iso_datetime(plan.get("updatedAt"))
            if legacy_updated:
                updated_candidates.append(legacy_updated)
        return TaskCenterStateRecord(
            user_id=user_id,
            state=ui_state,
            created_at=min(created_candidates) if created_candidates else now,
            updated_at=max(updated_candidates) if updated_candidates else now,
        )

    def upsert_task_center_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> TaskCenterStateRecord:
        self._initialize()
        ui_state, templates, plans = _normalize_task_center_payload(state)
        state_json = json.dumps(ui_state, ensure_ascii=False, separators=(",", ":"))
        now_aware = utcnow()
        now = now_aware.replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO user_task_center_states (user_id, state_json, created_at, updated_at)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      state_json = VALUES(state_json),
                      updated_at = VALUES(updated_at)
                    """,
                    (user_id, state_json, now, now),
                )
                # /tasks/state 是整包保存语义，计划相关关系表采用“全量覆盖”避免残留脏数据。
                cursor.execute("DELETE FROM user_task_plan_progress WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM user_task_plans WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM user_task_templates WHERE user_id = %s", (user_id,))
                for template in templates:
                    created_at = self._as_naive_utc(_parse_iso_datetime(template.get("createdAt")), now_aware)
                    updated_at = self._as_naive_utc(_parse_iso_datetime(template.get("updatedAt")), now_aware)
                    cursor.execute(
                        """
                        INSERT INTO user_task_templates (
                          user_id,
                          id,
                          title,
                          priority,
                          duration,
                          tag,
                          color,
                          icon,
                          note,
                          created_at,
                          updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            user_id,
                            template["id"],
                            template["title"],
                            template["priority"],
                            max(5, _safe_int(template.get("duration"), 30)),
                            template["tag"],
                            template["color"],
                            template["icon"],
                            template["note"],
                            created_at,
                            updated_at,
                        ),
                    )
                for plan, progress_map in plans:
                    start_at = self._as_naive_utc(_parse_iso_datetime(plan.get("startAt")), now_aware)
                    created_at = self._as_naive_utc(_parse_iso_datetime(plan.get("createdAt")), now_aware)
                    updated_at = self._as_naive_utc(_parse_iso_datetime(plan.get("updatedAt")), now_aware)
                    deleted_at = _parse_iso_datetime(plan.get("deletedAt"))
                    cursor.execute(
                        """
                        INSERT INTO user_task_plans (
                          user_id,
                          id,
                          template_id,
                          title,
                          kind,
                          start_at,
                          cycle,
                          priority,
                          duration,
                          color,
                          icon,
                          note,
                          tag,
                          is_deleted,
                          deleted_at,
                          created_at,
                          updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            user_id,
                            plan["id"],
                            plan["templateId"] or None,
                            plan["title"],
                            _normalize_task_kind(plan.get("kind")),
                            start_at,
                            plan["cycle"],
                            plan["priority"],
                            _normalize_task_duration(plan.get("duration"), kind=_normalize_task_kind(plan.get("kind"))),
                            plan["color"],
                            plan["icon"],
                            plan["note"],
                            plan["tag"],
                            1 if plan.get("isDeleted") else 0,
                            self._as_naive_utc(deleted_at, now_aware) if deleted_at else None,
                            created_at,
                            updated_at,
                        ),
                    )
                    for day_key, status in progress_map.items():
                        cursor.execute(
                            """
                            INSERT INTO user_task_plan_progress (
                              user_id,
                              plan_id,
                              day_key,
                              status,
                              created_at,
                              updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (
                                user_id,
                                plan["id"],
                                day_key,
                                _normalize_task_status(status, kind=_normalize_task_kind(plan.get("kind"))),
                                now,
                                now,
                            ),
                        )
        saved = self.get_task_center_state(user_id=user_id)
        if saved is None:
            raise ValueError("task center state not found after save")
        return saved

    def get_daily_record_state(self, *, user_id: str) -> DailyRecordStateRecord | None:
        self._initialize()
        raw_state_payload: dict[str, Any] = {}
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT state_json
                    FROM user_task_center_states
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                state_row = cursor.fetchone()
                cursor.execute(
                    """
                    SELECT user_id, selected_date, created_at, updated_at
                    FROM user_daily_record_preferences
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                daily_preference_row = cursor.fetchone()
                cursor.execute(
                    """
                    SELECT
                      day_key,
                      mood,
                      energy,
                      focus,
                      completion,
                      status_summary,
                      journal_happened,
                      journal_thoughts,
                      insight_content,
                      insight_updated_at,
                      insight_prompt_version,
                      created_at,
                      updated_at
                    FROM user_daily_records
                    WHERE user_id = %s
                    ORDER BY day_key ASC
                    """,
                    (user_id,),
                )
                daily_record_rows = cursor.fetchall()
        if state_row:
            try:
                parsed_payload = json.loads(state_row.get("state_json") or "{}")
            except json.JSONDecodeError:
                logger.warning("每日记录 legacy JSON 解析失败，回退为空对象：用户：%s", user_id)
                parsed_payload = {}
            if isinstance(parsed_payload, dict):
                raw_state_payload = parsed_payload

        selected_daily_date = _normalize_day_key(daily_preference_row.get("selected_date") if daily_preference_row else "")
        if not selected_daily_date:
            selected_daily_date = _normalize_day_key(raw_state_payload.get("dailyRecordDate"))

        daily_records_map: dict[str, dict[str, Any]] = {}
        for row in daily_record_rows:
            day_key = _normalize_day_key(row.get("day_key"))
            if not day_key:
                continue
            insight_updated_at = self._as_aware(row.get("insight_updated_at"))
            daily_records_map[day_key] = {
                "date": day_key,
                "status": {
                    "mood": _safe_text(row.get("mood"), ""),
                    "energy": _safe_text(row.get("energy"), ""),
                    "focus": _safe_text(row.get("focus"), ""),
                    "completion": _safe_text(row.get("completion"), ""),
                    "summary": _safe_text(row.get("status_summary"), ""),
                },
                "journal": {
                    "happened": _safe_text(row.get("journal_happened"), ""),
                    "thoughts": _safe_text(row.get("journal_thoughts"), ""),
                },
                "insight": {
                    "content": _safe_text(row.get("insight_content"), ""),
                    "updated_at": _format_iso_utc(insight_updated_at) if insight_updated_at else "",
                    "prompt_version": _safe_text(row.get("insight_prompt_version"), ""),
                },
            }

        if not daily_records_map:
            legacy_daily_records = raw_state_payload.get("dailyRecords")
            if isinstance(legacy_daily_records, dict):
                for day_key_raw, row_payload in legacy_daily_records.items():
                    day_key = _normalize_day_key(day_key_raw)
                    if not day_key:
                        continue
                    normalized_daily = _normalize_daily_record_entry(row_payload, day_key=day_key)
                    if normalized_daily is not None:
                        daily_records_map[day_key] = normalized_daily

        if not selected_daily_date and not daily_records_map:
            return None

        state: dict[str, Any] = {}
        if selected_daily_date:
            state["dailyRecordDate"] = selected_daily_date
        if daily_records_map:
            state["dailyRecords"] = daily_records_map

        now = utcnow()
        created_candidates: list[datetime] = []
        updated_candidates: list[datetime] = []
        if daily_preference_row:
            created_candidates.append(self._as_aware(daily_preference_row.get("created_at")) or now)
            updated_candidates.append(self._as_aware(daily_preference_row.get("updated_at")) or now)
        for row in daily_record_rows:
            created_candidates.append(self._as_aware(row.get("created_at")) or now)
            updated_candidates.append(self._as_aware(row.get("updated_at")) or now)
        for row in daily_records_map.values():
            insight_dt = _parse_iso_datetime((row.get("insight") or {}).get("updated_at")) if isinstance(row, dict) else None
            if insight_dt:
                updated_candidates.append(insight_dt)
        created_at = min(created_candidates) if created_candidates else now
        updated_at = max(updated_candidates) if updated_candidates else now
        return DailyRecordStateRecord(
            user_id=user_id,
            state=state,
            created_at=created_at,
            updated_at=updated_at,
        )

    def upsert_daily_record_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> DailyRecordStateRecord:
        self._initialize()
        _, daily_selected_date, daily_records = _extract_daily_record_payload(state)
        now_aware = utcnow()
        now = now_aware.replace(tzinfo=None)
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM user_daily_records WHERE user_id = %s", (user_id,))
                for day_key in sorted(daily_records.keys()):
                    record = daily_records[day_key]
                    status = record.get("status") if isinstance(record.get("status"), dict) else {}
                    journal = record.get("journal") if isinstance(record.get("journal"), dict) else {}
                    insight = record.get("insight") if isinstance(record.get("insight"), dict) else {}
                    insight_updated_raw = _parse_iso_datetime(insight.get("updated_at") or insight.get("updatedAt"))
                    insight_updated_at = self._as_naive_utc(insight_updated_raw, now_aware) if insight_updated_raw else None
                    cursor.execute(
                        """
                        INSERT INTO user_daily_records (
                          user_id,
                          day_key,
                          mood,
                          energy,
                          focus,
                          completion,
                          status_summary,
                          journal_happened,
                          journal_thoughts,
                          insight_content,
                          insight_updated_at,
                          insight_prompt_version,
                          created_at,
                          updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            user_id,
                            day_key,
                            _safe_text(status.get("mood"), ""),
                            _safe_text(status.get("energy"), ""),
                            _safe_text(status.get("focus"), ""),
                            _safe_text(status.get("completion"), ""),
                            _safe_text(status.get("summary"), ""),
                            _safe_text(journal.get("happened"), ""),
                            _safe_text(journal.get("thoughts"), ""),
                            _safe_text(insight.get("content"), ""),
                            insight_updated_at,
                            _safe_text(insight.get("prompt_version") or insight.get("promptVersion"), ""),
                            now,
                            now,
                        ),
                    )
                cursor.execute(
                    """
                    INSERT INTO user_daily_record_preferences (user_id, selected_date, created_at, updated_at)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      selected_date = VALUES(selected_date),
                      updated_at = VALUES(updated_at)
                    """,
                    (user_id, daily_selected_date, now, now),
                )
        saved = self.get_daily_record_state(user_id=user_id)
        if saved is None:
            return DailyRecordStateRecord(user_id=user_id, state={}, created_at=now_aware, updated_at=now_aware)
        return saved

    def list_admin_user_summaries(self) -> list[AdminUserSummaryRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      u.id,
                      u.username,
                      u.display_name,
                      MAX(a.user_id IS NOT NULL) AS has_auth_account,
                      COUNT(DISTINCT s.id) AS session_count,
                      COUNT(m.id) AS message_count,
                      SUM(CASE WHEN m.role = 'assistant' THEN 1 ELSE 0 END) AS turn_count,
                      COALESCE(SUM(CASE WHEN m.role = 'assistant' THEN m.total_tokens ELSE 0 END), 0) AS total_tokens,
                      COALESCE(AVG(CASE WHEN m.role = 'assistant' AND m.duration_ms > 0 THEN m.duration_ms ELSE NULL END), 0) AS avg_duration_ms,
                      MAX(m.created_at) AS last_message_at
                    FROM users u
                    LEFT JOIN user_auth_accounts a ON a.user_id = u.id AND a.is_active = 1
                    LEFT JOIN chat_sessions s ON s.user_id = u.id AND s.is_deleted = 0
                    LEFT JOIN chat_messages m ON m.session_id = s.id
                    WHERE u.is_active = 1
                    GROUP BY u.id, u.username, u.display_name
                    ORDER BY last_message_at DESC, u.username ASC
                    """
                )
                rows = cursor.fetchall()
        filtered_rows = [
            row
            for row in rows
            if row["id"] != self.default_user.id
            or int(row.get("session_count") or 0) > 0
            or bool(row.get("has_auth_account"))
        ]
        return [
            AdminUserSummaryRecord(
                id=row["id"],
                username=row["username"],
                display_name=row["display_name"],
                session_count=int(row.get("session_count") or 0),
                message_count=int(row.get("message_count") or 0),
                turn_count=int(row.get("turn_count") or 0),
                total_tokens=int(row.get("total_tokens") or 0),
                avg_duration_ms=int(row.get("avg_duration_ms") or 0),
                last_message_at=self._as_aware(row.get("last_message_at")),
            )
            for row in filtered_rows
        ]

    def list_admin_sessions(self, *, user_id: str) -> list[AdminSessionSummaryRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      s.id,
                      s.user_id,
                      s.title,
                      s.book_title,
                      s.author,
                      s.created_at,
                      s.updated_at,
                      s.last_message_at,
                      COUNT(m.id) AS message_count,
                      SUM(CASE WHEN m.role = 'assistant' THEN 1 ELSE 0 END) AS turn_count,
                      COALESCE(SUM(CASE WHEN m.role = 'assistant' THEN m.total_tokens ELSE 0 END), 0) AS total_tokens,
                      COALESCE(AVG(CASE WHEN m.role = 'assistant' AND m.duration_ms > 0 THEN m.duration_ms ELSE NULL END), 0) AS avg_duration_ms
                    FROM chat_sessions s
                    LEFT JOIN chat_messages m ON m.session_id = s.id
                    WHERE s.user_id = %s AND s.is_deleted = 0
                    GROUP BY s.id, s.user_id, s.title, s.book_title, s.author, s.created_at, s.updated_at, s.last_message_at
                    ORDER BY COALESCE(s.last_message_at, s.updated_at) DESC
                    """,
                    (user_id,),
                )
                rows = cursor.fetchall()
        return [
            AdminSessionSummaryRecord(
                id=row["id"],
                user_id=row["user_id"],
                title=row["title"],
                book_title=row.get("book_title"),
                author=row.get("author"),
                created_at=self._as_aware(row["created_at"]) or utcnow(),
                updated_at=self._as_aware(row["updated_at"]) or utcnow(),
                last_message_at=self._as_aware(row.get("last_message_at")),
                message_count=int(row.get("message_count") or 0),
                turn_count=int(row.get("turn_count") or 0),
                total_tokens=int(row.get("total_tokens") or 0),
                avg_duration_ms=int(row.get("avg_duration_ms") or 0),
            )
            for row in rows
        ]

    def list_session_turns(self, *, session_id: str) -> list[ChatTurnRecord]:
        messages = self.list_messages(session_id=session_id)
        turns: list[ChatTurnRecord] = []
        pending_user: ChatMessageRecord | None = None
        for message in messages:
            if message.role == "user":
                pending_user = message
                continue
            if message.role != "assistant" or pending_user is None:
                continue
            turns.append(
                ChatTurnRecord(
                    session_id=session_id,
                    turn_index=len(turns) + 1,
                    user_message=pending_user,
                    assistant_message=message,
                    mode=message.mode or pending_user.mode,
                    prompt_tokens=message.prompt_tokens,
                    completion_tokens=message.completion_tokens,
                    total_tokens=message.total_tokens,
                    duration_ms=message.duration_ms,
                    created_at=message.created_at,
                )
            )
            pending_user = None
        return turns


def build_chat_repository(config: dict[str, Any]) -> ChatRepository:
    database = config.get("database", {})
    backend = str(database.get("backend") or "memory").lower()
    if backend == "mysql":
        return MySQLChatRepository(database)
    return InMemoryChatRepository()

