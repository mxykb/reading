from __future__ import annotations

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


class ChatRepository(Protocol):
    def get_default_user(self) -> UserRecord:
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
    ) -> ChatMessageRecord:
        ...

    def list_sessions(self, *, user_id: str) -> list[ChatSessionRecord]:
        ...

    def list_messages(self, *, session_id: str, user_id: str | None = None) -> list[ChatMessageRecord]:
        ...

    def list_recent_messages(self, *, session_id: str, limit: int = 12) -> list[ChatMessageRecord]:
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
        self._sessions: dict[str, ChatSessionRecord] = {}
        self._messages: dict[str, list[ChatMessageRecord]] = {}
        self._lock = RLock()
        logger.info("初始化内存聊天仓储：默认用户：%s", self.default_user.id)

    def get_default_user(self) -> UserRecord:
        return self.default_user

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
            rows = [item for item in self._sessions.values() if item.user_id == user_id]
        return sorted(rows, key=lambda item: item.last_message_at or item.updated_at, reverse=True)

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
                            CREATE TABLE IF NOT EXISTS chat_sessions (
                              id VARCHAR(128) PRIMARY KEY,
                              user_id VARCHAR(64) NOT NULL,
                              title VARCHAR(255) NOT NULL,
                              book_title VARCHAR(255) NULL,
                              author VARCHAR(255) NULL,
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
                              INDEX idx_chat_messages_session_time (session_id, created_at),
                              INDEX idx_chat_messages_user_time (user_id, created_at),
                              CONSTRAINT fk_chat_messages_session FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
            self._initialized = True
        self._ensure_default_user()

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
    ) -> ChatMessageRecord:
        self._initialize()
        created_at = created_at or utcnow()
        db_created_at = created_at.replace(tzinfo=None)
        record_id = uuid4().hex
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO chat_messages (id, session_id, user_id, role, content, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (record_id, session_id, user_id, role, content, db_created_at),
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
                    WHERE s.user_id = %s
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
                    SELECT id, session_id, user_id, role, content, created_at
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
            )
            for row in rows
        ]

    def list_recent_messages(self, *, session_id: str, limit: int = 12) -> list[ChatMessageRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, session_id, user_id, role, content, created_at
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
            )
            for row in rows
        ]


def build_chat_repository(config: dict[str, Any]) -> ChatRepository:
    database = config.get("database", {})
    backend = str(database.get("backend") or "memory").lower()
    if backend == "mysql":
        return MySQLChatRepository(database)
    return InMemoryChatRepository()

