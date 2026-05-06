from __future__ import annotations

import json
from datetime import datetime, timezone
from threading import RLock
from typing import Any
from uuid import uuid4

from app.domain.models import (
    LongTermFact,
    MemorySegment,
    PhaseMemory,
    TurnMemoryEvaluationRecord,
)
from app.memory.inmemory import InMemoryStructuredMemoryRepository
from app.memory.repository import StructuredMemoryRepository
from app.utils.logging import get_logger

logger = get_logger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MySQLStructuredMemoryRepository(StructuredMemoryRepository):
    """MySQL 实现，负责持久化结构化记忆和阶段窗口。"""

    def __init__(self, config: dict[str, Any]) -> None:
        database = config.get("database", config)
        mysql = database.get("mysql", database.get("memory_mysql", {}))
        self.host = str(mysql.get("host") or "127.0.0.1")
        self.port = int(mysql.get("port") or 3306)
        self.username = str(mysql.get("username") or "root")
        self.password = str(mysql.get("password") or "")
        self.database = str(mysql.get("database") or "reading_growth")
        self.charset = str(mysql.get("charset") or "utf8mb4")
        self.auto_create_database = bool(mysql.get("auto_create_database", True))
        self.auto_create_tables = bool(mysql.get("auto_create_tables", True))
        self._initialized = False
        self._lock = RLock()
        logger.info(
            "初始化 MySQL 结构化记忆仓储配置：%s:%d/%s",
            self.host,
            self.port,
            self.database,
        )

    def _import_pymysql(self):
        try:
            import pymysql
            import pymysql.cursors
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("MySQL structured memory repository requires `pymysql`.") from exc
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

    @staticmethod
    def _as_aware(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo:
            return value
        return value.replace(tzinfo=timezone.utc)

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
                            CREATE TABLE IF NOT EXISTS memory_segments (
                              id VARCHAR(64) PRIMARY KEY,
                              user_id VARCHAR(64) NOT NULL,
                              thread_id VARCHAR(128) NOT NULL,
                              segment_index INT NOT NULL,
                              start_message_id VARCHAR(64) NULL,
                              end_message_id VARCHAR(64) NULL,
                              start_turn_index INT NOT NULL,
                              end_turn_index INT NULL,
                              status VARCHAR(16) NOT NULL,
                              closed_by VARCHAR(32) NULL,
                              created_at DATETIME(6) NOT NULL,
                              closed_at DATETIME(6) NULL,
                              UNIQUE KEY uq_memory_segments_thread_index (thread_id, segment_index),
                              INDEX idx_memory_segments_thread_status (thread_id, status)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS turn_memory_evaluations (
                              id VARCHAR(64) PRIMARY KEY,
                              user_id VARCHAR(64) NOT NULL,
                              thread_id VARCHAR(128) NOT NULL,
                              segment_id VARCHAR(64) NOT NULL,
                              turn_index INT NOT NULL,
                              user_message_id VARCHAR(64) NOT NULL,
                              assistant_message_id VARCHAR(64) NOT NULL,
                              conversation_quality_score INT NOT NULL,
                              quality_reason TEXT NOT NULL,
                              is_phase_memory_worthy TINYINT(1) NOT NULL,
                              phase_memory_reason TEXT NOT NULL,
                              long_term_fact_signal TINYINT(1) NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              UNIQUE KEY uq_turn_memory_eval_assistant (assistant_message_id),
                              INDEX idx_turn_memory_eval_thread_turn (thread_id, turn_index)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS phase_memories (
                              id VARCHAR(64) PRIMARY KEY,
                              segment_id VARCHAR(64) NOT NULL,
                              thread_id VARCHAR(128) NOT NULL,
                              user_id VARCHAR(64) NOT NULL,
                              batch_no INT NOT NULL,
                              start_turn_index INT NOT NULL,
                              end_turn_index INT NOT NULL,
                              summary MEDIUMTEXT NOT NULL,
                              themes JSON NOT NULL,
                              open_questions JSON NOT NULL,
                              next_actions JSON NOT NULL,
                              source_turn_count INT NOT NULL,
                              created_at DATETIME(6) NOT NULL,
                              UNIQUE KEY uq_phase_memories_segment_batch (segment_id, batch_no),
                              INDEX idx_phase_memories_thread_turn (thread_id, end_turn_index)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
                        cursor.execute(
                            """
                            CREATE TABLE IF NOT EXISTS long_term_facts (
                              id VARCHAR(64) PRIMARY KEY,
                              user_id VARCHAR(64) NOT NULL,
                              fact_type VARCHAR(32) NOT NULL,
                              content TEXT NOT NULL,
                              confidence DOUBLE NOT NULL,
                              evidence TEXT NOT NULL,
                              source_thread_id VARCHAR(128) NOT NULL,
                              source_segment_id VARCHAR(64) NOT NULL,
                              source_turn_index INT NOT NULL,
                              status VARCHAR(16) NOT NULL,
                              valid_from DATETIME(6) NOT NULL,
                              valid_to DATETIME(6) NULL,
                              updated_at DATETIME(6) NOT NULL,
                              INDEX idx_long_term_facts_user_status (user_id, status, updated_at)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                            """
                        )
            self._initialized = True

    def get_or_create_open_segment(self, *, user_id: str, thread_id: str) -> MemorySegment:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM memory_segments
                    WHERE thread_id = %s AND status = 'open'
                    ORDER BY segment_index DESC
                    LIMIT 1
                    """,
                    (thread_id,),
                )
                row = cursor.fetchone()
                if row:
                    return self._segment_from_row(row)

                cursor.execute(
                    """
                    SELECT segment_index, end_turn_index
                    FROM memory_segments
                    WHERE thread_id = %s
                    ORDER BY segment_index DESC
                    LIMIT 1
                    """,
                    (thread_id,),
                )
                previous = cursor.fetchone()
                segment = MemorySegment(
                    id=uuid4().hex,
                    user_id=user_id,
                    thread_id=thread_id,
                    segment_index=int(previous["segment_index"]) + 1 if previous else 1,
                    start_turn_index=int(previous.get("end_turn_index") or 0) + 1 if previous else 1,
                    created_at=utcnow(),
                )
                cursor.execute(
                    """
                    INSERT INTO memory_segments (
                      id, user_id, thread_id, segment_index, start_message_id, end_message_id,
                      start_turn_index, end_turn_index, status, closed_by, created_at, closed_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        segment.id,
                        segment.user_id,
                        segment.thread_id,
                        segment.segment_index,
                        segment.start_message_id,
                        segment.end_message_id,
                        segment.start_turn_index,
                        segment.end_turn_index,
                        segment.status,
                        segment.closed_by,
                        segment.created_at.replace(tzinfo=None),
                        None,
                    ),
                )
                return segment

    def close_segment(
        self,
        *,
        segment_id: str,
        end_message_id: str | None,
        end_turn_index: int,
        closed_by: str,
    ) -> MemorySegment:
        self._initialize()
        closed_at = utcnow()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE memory_segments
                    SET end_message_id = %s,
                        end_turn_index = %s,
                        status = 'closed',
                        closed_by = %s,
                        closed_at = %s
                    WHERE id = %s
                    """,
                    (end_message_id, end_turn_index, closed_by, closed_at.replace(tzinfo=None), segment_id),
                )
                cursor.execute("SELECT * FROM memory_segments WHERE id = %s", (segment_id,))
                row = cursor.fetchone()
        return self._segment_from_row(row)

    def list_segments(self, *, thread_id: str) -> list[MemorySegment]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM memory_segments WHERE thread_id = %s ORDER BY segment_index ASC",
                    (thread_id,),
                )
                rows = cursor.fetchall()
        return [self._segment_from_row(row) for row in rows]

    def save_turn_evaluation(self, record: TurnMemoryEvaluationRecord) -> TurnMemoryEvaluationRecord:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO turn_memory_evaluations (
                      id, user_id, thread_id, segment_id, turn_index, user_message_id, assistant_message_id,
                      conversation_quality_score, quality_reason, is_phase_memory_worthy,
                      phase_memory_reason, long_term_fact_signal, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      conversation_quality_score = VALUES(conversation_quality_score),
                      quality_reason = VALUES(quality_reason),
                      is_phase_memory_worthy = VALUES(is_phase_memory_worthy),
                      phase_memory_reason = VALUES(phase_memory_reason),
                      long_term_fact_signal = VALUES(long_term_fact_signal),
                      created_at = VALUES(created_at)
                    """,
                    (
                        record.id,
                        record.user_id,
                        record.thread_id,
                        record.segment_id,
                        record.turn_index,
                        record.user_message_id,
                        record.assistant_message_id,
                        record.conversation_quality_score,
                        record.quality_reason,
                        int(record.is_phase_memory_worthy),
                        record.phase_memory_reason,
                        int(record.long_term_fact_signal),
                        record.created_at.replace(tzinfo=None),
                    ),
                )
        return record

    def list_turn_evaluations(self, *, thread_id: str) -> list[TurnMemoryEvaluationRecord]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM turn_memory_evaluations WHERE thread_id = %s ORDER BY turn_index ASC",
                    (thread_id,),
                )
                rows = cursor.fetchall()
        return [self._turn_eval_from_row(row) for row in rows]

    def save_phase_memory(self, memory: PhaseMemory) -> None:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO phase_memories (
                      id, segment_id, thread_id, user_id, batch_no, start_turn_index, end_turn_index,
                      summary, themes, open_questions, next_actions, source_turn_count, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      summary = VALUES(summary),
                      themes = VALUES(themes),
                      open_questions = VALUES(open_questions),
                      next_actions = VALUES(next_actions),
                      source_turn_count = VALUES(source_turn_count),
                      created_at = VALUES(created_at)
                    """,
                    (
                        memory.id,
                        memory.segment_id,
                        memory.thread_id,
                        memory.user_id,
                        memory.batch_no,
                        memory.start_turn_index,
                        memory.end_turn_index,
                        memory.summary,
                        json.dumps(memory.themes, ensure_ascii=False),
                        json.dumps(memory.open_questions, ensure_ascii=False),
                        json.dumps(memory.next_actions, ensure_ascii=False),
                        memory.source_turn_count,
                        memory.created_at.replace(tzinfo=None),
                    ),
                )

    def list_phase_memories(self, *, segment_id: str) -> list[PhaseMemory]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM phase_memories WHERE segment_id = %s ORDER BY batch_no ASC",
                    (segment_id,),
                )
                rows = cursor.fetchall()
        return [self._phase_memory_from_row(row) for row in rows]

    def list_phase_memories_for_thread(self, *, thread_id: str) -> list[PhaseMemory]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM phase_memories WHERE thread_id = %s ORDER BY start_turn_index ASC",
                    (thread_id,),
                )
                rows = cursor.fetchall()
        return [self._phase_memory_from_row(row) for row in rows]

    def upsert_long_term_fact(self, fact: LongTermFact) -> LongTermFact:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE long_term_facts
                    SET status = 'superseded', valid_to = %s, updated_at = %s
                    WHERE user_id = %s AND fact_type = %s AND status = 'active' AND content <> %s
                    """,
                    (
                        fact.valid_from.replace(tzinfo=None),
                        fact.updated_at.replace(tzinfo=None),
                        fact.user_id,
                        fact.fact_type,
                        fact.content,
                    ),
                )
                cursor.execute(
                    """
                    INSERT INTO long_term_facts (
                      id, user_id, fact_type, content, confidence, evidence, source_thread_id,
                      source_segment_id, source_turn_index, status, valid_from, valid_to, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        fact.id,
                        fact.user_id,
                        fact.fact_type,
                        fact.content,
                        fact.confidence,
                        fact.evidence,
                        fact.source_thread_id,
                        fact.source_segment_id,
                        fact.source_turn_index,
                        fact.status,
                        fact.valid_from.replace(tzinfo=None),
                        fact.valid_to.replace(tzinfo=None) if fact.valid_to else None,
                        fact.updated_at.replace(tzinfo=None),
                    ),
                )
        return fact

    def list_active_long_term_facts(self, *, user_id: str) -> list[LongTermFact]:
        self._initialize()
        with self._connect(database=self.database) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM long_term_facts
                    WHERE user_id = %s AND status = 'active'
                    ORDER BY updated_at DESC
                    """,
                    (user_id,),
                )
                rows = cursor.fetchall()
        return [self._fact_from_row(row) for row in rows]

    def _segment_from_row(self, row: dict[str, Any]) -> MemorySegment:
        return MemorySegment(
            id=row["id"],
            user_id=row["user_id"],
            thread_id=row["thread_id"],
            segment_index=int(row["segment_index"]),
            start_message_id=row.get("start_message_id"),
            end_message_id=row.get("end_message_id"),
            start_turn_index=int(row["start_turn_index"]),
            end_turn_index=int(row["end_turn_index"]) if row.get("end_turn_index") is not None else None,
            status=row["status"],
            closed_by=row.get("closed_by"),
            created_at=self._as_aware(row["created_at"]) or utcnow(),
            closed_at=self._as_aware(row.get("closed_at")),
        )

    def _turn_eval_from_row(self, row: dict[str, Any]) -> TurnMemoryEvaluationRecord:
        return TurnMemoryEvaluationRecord(
            id=row["id"],
            user_id=row["user_id"],
            thread_id=row["thread_id"],
            segment_id=row["segment_id"],
            turn_index=int(row["turn_index"]),
            user_message_id=row["user_message_id"],
            assistant_message_id=row["assistant_message_id"],
            conversation_quality_score=int(row["conversation_quality_score"]),
            quality_reason=row["quality_reason"],
            is_phase_memory_worthy=bool(row["is_phase_memory_worthy"]),
            phase_memory_reason=row["phase_memory_reason"],
            long_term_fact_signal=bool(row["long_term_fact_signal"]),
            created_at=self._as_aware(row["created_at"]) or utcnow(),
        )

    def _phase_memory_from_row(self, row: dict[str, Any]) -> PhaseMemory:
        return PhaseMemory(
            id=row["id"],
            segment_id=row["segment_id"],
            thread_id=row["thread_id"],
            user_id=row["user_id"],
            batch_no=int(row["batch_no"]),
            start_turn_index=int(row["start_turn_index"]),
            end_turn_index=int(row["end_turn_index"]),
            summary=row["summary"],
            themes=json.loads(row.get("themes") or "[]"),
            open_questions=json.loads(row.get("open_questions") or "[]"),
            next_actions=json.loads(row.get("next_actions") or "[]"),
            source_turn_count=int(row["source_turn_count"]),
            created_at=self._as_aware(row["created_at"]) or utcnow(),
        )

    def _fact_from_row(self, row: dict[str, Any]) -> LongTermFact:
        return LongTermFact(
            id=row["id"],
            user_id=row["user_id"],
            fact_type=row["fact_type"],
            content=row["content"],
            confidence=float(row["confidence"]),
            evidence=row["evidence"],
            source_thread_id=row["source_thread_id"],
            source_segment_id=row["source_segment_id"],
            source_turn_index=int(row["source_turn_index"]),
            status=row["status"],
            valid_from=self._as_aware(row["valid_from"]) or utcnow(),
            valid_to=self._as_aware(row.get("valid_to")),
            updated_at=self._as_aware(row["updated_at"]) or utcnow(),
        )


def build_structured_memory_repository(config: dict[str, Any]) -> StructuredMemoryRepository:
    database = config.get("database", {})
    backend = str(database.get("backend") or "memory").lower()
    if backend == "mysql":
        return MySQLStructuredMemoryRepository(config)
    return InMemoryStructuredMemoryRepository()
