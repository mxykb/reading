from __future__ import annotations

import copy
import json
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


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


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
            for session_id, session in list(self._sessions.items()):
                if session.user_id == user_id:
                    self._deleted_sessions[session_id] = utcnow()
            return True

    def get_task_center_state(self, *, user_id: str) -> TaskCenterStateRecord | None:
        with self._lock:
            record = self._task_center_states.get(user_id)
            if record is None:
                return None
            return TaskCenterStateRecord(
                user_id=record.user_id,
                state=copy.deepcopy(record.state),
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

    def upsert_task_center_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> TaskCenterStateRecord:
        with self._lock:
            now = utcnow()
            existing = self._task_center_states.get(user_id)
            record = TaskCenterStateRecord(
                user_id=user_id,
                state=copy.deepcopy(state),
                created_at=existing.created_at if existing else now,
                updated_at=now,
            )
            self._task_center_states[user_id] = record
            return TaskCenterStateRecord(
                user_id=record.user_id,
                state=copy.deepcopy(record.state),
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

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
                self._ensure_chat_message_columns()
                self._ensure_chat_session_columns()
                self._ensure_user_columns()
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
                row = cursor.fetchone()
        if not row:
            return None
        try:
            state_payload = json.loads(row.get("state_json") or "{}")
        except json.JSONDecodeError:
            logger.warning("任务中心状态 JSON 解析失败，回退为空对象：用户：%s", user_id)
            state_payload = {}
        if not isinstance(state_payload, dict):
            state_payload = {}
        return TaskCenterStateRecord(
            user_id=row["user_id"],
            state=state_payload,
            created_at=self._as_aware(row["created_at"]) or utcnow(),
            updated_at=self._as_aware(row["updated_at"]) or utcnow(),
        )

    def upsert_task_center_state(
        self,
        *,
        user_id: str,
        state: dict[str, Any],
    ) -> TaskCenterStateRecord:
        self._initialize()
        payload = state if isinstance(state, dict) else {}
        state_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        now = utcnow().replace(tzinfo=None)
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
        saved = self.get_task_center_state(user_id=user_id)
        if saved is None:
            raise ValueError("task center state not found after save")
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

