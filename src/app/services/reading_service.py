from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject, GrowthCard, MemorySegment, UserArchive
from app.graph.builder import build_reading_graph
from app.graph.chat_pipeline_builder import build_chat_pipeline
from app.graph.chat_pipeline_nodes import ChatPipelineNodes
from app.graph.memory_pipeline_builder import build_memory_pipeline
from app.graph.memory_pipeline_nodes import MemoryPipelineNodes
from app.graph.nodes import GraphNodes
from app.llm.client import ReadingCoachLLM, create_llm_client
from app.memory.inmemory import (
    InMemoryGrowthCardRepository,
    InMemoryMemoryRepository,
    InMemoryStructuredMemoryRepository,
)
from app.memory.repository import (
    GrowthCardRepository,
    LongTermRepository,
    MemoryRepository,
    StructuredMemoryRepository,
)
from app.persistence.chat_repository import (
    ChatMessageRecord,
    ChatRepository,
    ChatTurnRecord,
    InMemoryChatRepository,
    UserRecord,
    build_session_title,
)
from app.services.archive_storage import ArchiveStorage
from app.services.memory_job_runner import MemoryJobRunner, ThreadPoolMemoryJobRunner
from app.services.render_service import RenderService
from app.utils.logging import get_logger
from app.utils.tracing import (
    ChatTraceCollector,
    SessionTraceWriter,
    reset_active_trace_collector,
    set_active_trace_collector,
)

logger = get_logger(__name__)

if TYPE_CHECKING:
    from app.services.user_settings_service import UserSettingsService


@dataclass
class ChatResult:
    """Service-layer return object for `/chat`."""

    thread_id: str
    mode: ReadingMode | None
    analysis_object: AnalysisObject | None
    growth_card: GrowthCard | None
    response: str
    archive: UserArchive | None = None


@dataclass
class ConversationEntry:
    """One user/assistant turn stored in memory for the current process."""

    role: str
    content: str


class ReadingService:
    """Core reading assistant service for graph execution and memory access."""

    def __init__(
        self,
        *,
        llm: ReadingCoachLLM | None = None,
        memory_repo: MemoryRepository | None = None,
        card_repo: GrowthCardRepository | None = None,
        long_term_repo: LongTermRepository | None = None,
        structured_memory_repo: StructuredMemoryRepository | None = None,
        renderer: RenderService | None = None,
        archive_storage: ArchiveStorage | None = None,
        checkpointer: Any | None = None,
        trace_writer: SessionTraceWriter | None = None,
        chat_repository: ChatRepository | None = None,
        memory_job_runner: MemoryJobRunner | None = None,
        default_user_id: str = "default-user",
    ) -> None:
        # In-memory defaults keep MVP easy to run while preserving repository abstraction.
        self.memory_repo = memory_repo or InMemoryMemoryRepository()
        self.card_repo = card_repo or InMemoryGrowthCardRepository()
        self.long_term_repo = long_term_repo or self.card_repo
        self.structured_memory_repo = structured_memory_repo or InMemoryStructuredMemoryRepository()
        self.renderer = renderer or RenderService()
        self.archive_storage = archive_storage or ArchiveStorage()
        self.llm = llm or create_llm_client()
        # LangGraph checkpointer persists thread-scoped state.
        self.checkpointer = checkpointer or MemorySaver()
        # Session trace writer persists human-readable records by thread_id.
        self.trace_writer = trace_writer or SessionTraceWriter()
        self.chat_repository = chat_repository or InMemoryChatRepository()
        self.memory_job_runner = memory_job_runner or ThreadPoolMemoryJobRunner()
        self.default_user_id = default_user_id
        self.user_settings_service: UserSettingsService | None = None
        # 普通聊天只保存在当前进程内；点击生成卡片时，会总结上次归档后的这段聊天。
        self.conversation_logs: dict[str, list[ConversationEntry]] = {}
        self.last_card_offsets: dict[str, int] = {}
        # stream_chat 仍然只 yield 文本；这里保存本次流式链路产生的归档对象，供 WebSocket done 事件带回前端。
        self.last_stream_archives: dict[str, UserArchive] = {}

        nodes = GraphNodes(
            llm=self.llm,
            memory_repo=self.memory_repo,
            card_repo=self.card_repo,
            long_term_repo=self.long_term_repo,
            renderer=self.renderer,
        )
        self.graph = build_reading_graph(nodes, checkpointer=self.checkpointer)
        self.chat_graph = build_chat_pipeline(
            ChatPipelineNodes(
                llm=self.llm,
                structured_memory_repo=self.structured_memory_repo,
                chat_repository=self.chat_repository,
            )
        )
        self.memory_graph = build_memory_pipeline(
            MemoryPipelineNodes(
                llm=self.llm,
                structured_memory_repo=self.structured_memory_repo,
                chat_repository=self.chat_repository,
            )
        )

        logger.info(
            "服务初始化完成：模型：%s 会话记忆仓储：%s 卡片仓储：%s 长期仓储：%s 结构化记忆仓储：%s 归档存储：%s 检查点：%s 追踪写入器：%s",
            type(self.llm).__name__,
            type(self.memory_repo).__name__,
            type(self.card_repo).__name__,
            type(self.long_term_repo).__name__,
            type(self.structured_memory_repo).__name__,
            type(self.archive_storage).__name__,
            type(self.checkpointer).__name__,
            type(self.trace_writer).__name__,
        )

    @property
    def assistant_user_id(self) -> str:
        return self.assistant_user_id_for_llm(self.llm)

    @staticmethod
    def assistant_user_id_for_llm(llm: ReadingCoachLLM) -> str:
        model = getattr(llm, "model", None)
        model_name = (
            getattr(model, "model_name", None)
            or getattr(model, "model", None)
            or getattr(llm, "model_name", None)
            or getattr(llm, "model", None)
        )
        return str(model_name or type(llm).__name__)

    def _resolve_llm_for_user(self, user_id: str) -> ReadingCoachLLM:
        if self.user_settings_service is None:
            return self.llm
        try:
            return self.user_settings_service.resolve_llm_for_user(
                user_id=user_id,
                fallback_llm=self.llm,
            )
        except Exception as exc:
            logger.warning("按用户设置解析模型失败，回退到默认模型：用户：%s 错误：%s", user_id, exc)
            return self.llm

    def get_current_user(self) -> UserRecord:
        return self.chat_repository.get_default_user()

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        return self.chat_repository.get_user_by_id(user_id)

    def _resolve_user(self, user_id: str | None = None) -> UserRecord:
        if user_id:
            user = self.get_user_by_id(user_id)
            if user is None:
                raise ValueError("user not found")
            return user
        return self.get_current_user()

    def list_chat_sessions(self, *, user_id: str | None = None):
        user = self._resolve_user(user_id)
        return self.chat_repository.list_sessions(user_id=user.id)

    def list_chat_messages(self, thread_id: str, *, user_id: str | None = None) -> list[ChatMessageRecord]:
        user = self._resolve_user(user_id)
        return self.chat_repository.list_messages(session_id=thread_id, user_id=user.id)

    def delete_chat_session(self, thread_id: str, *, user_id: str | None = None) -> bool:
        """Soft-delete one current-user session while keeping backend messages available."""
        user = self._resolve_user(user_id)
        return self.chat_repository.soft_delete_session(session_id=thread_id, user_id=user.id)

    def list_archives(self, *, user_id: str | None = None) -> list[UserArchive]:
        """Return current user's persisted archives, independent from session list visibility."""
        user = self._resolve_user(user_id)
        return self.archive_storage.list_archives(user_id=user.id)

    def pop_last_stream_archive(self, thread_id: str) -> UserArchive | None:
        """Return and clear archive metadata created during the latest stream_chat call."""
        return self.last_stream_archives.pop(thread_id, None)

    def list_admin_user_summaries(self):
        return self.chat_repository.list_admin_user_summaries()

    def list_admin_sessions(self, user_id: str):
        return self.chat_repository.list_admin_sessions(user_id=user_id)

    def list_admin_session_turns(self, session_id: str):
        return self.chat_repository.list_session_turns(session_id=session_id)

    def list_admin_user_long_term_facts(self, user_id: str):
        return self.structured_memory_repo.list_active_long_term_facts(user_id=user_id)

    def list_admin_session_memory_records(self, session_id: str) -> dict[str, list[Any]]:
        # 后台直接查看结构化记忆原始内容时，需要按会话聚合同一个 thread 下的 segment、阶段总结和单轮评估。
        return {
            "segments": self.structured_memory_repo.list_segments(thread_id=session_id),
            "phase_memories": self.structured_memory_repo.list_phase_memories_for_thread(thread_id=session_id),
            "turn_memory_evaluations": self.structured_memory_repo.list_turn_evaluations(thread_id=session_id),
        }

    def chat(
        self,
        *,
        thread_id: str,
        message: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
        request_id: str | None = None,
        user_id: str | None = None,
    ) -> ChatResult:
        logger.info(
            "开始处理聊天：线程：%s 请求ID：%s 模式提示：%s 消息长度：%d",
            thread_id,
            request_id,
            mode,
            len(message or ""),
        )

        trace = ChatTraceCollector(
            thread_id=thread_id,
            user_input=message or "",
            mode_hint=mode,
            request_id=request_id,
        )
        trace_token = set_active_trace_collector(trace)
        graph_step_idx: int | None = None

        try:
            validate_step_idx = trace.start_step(
                name="参数校验",
                input_payload={"thread_id": thread_id, "message": message},
            )
            if not message or not message.strip():
                response = "## 输入为空\n\n请输入要分析的阅读内容或问题。"
                trace.end_step(
                    validate_step_idx,
                    output_payload={"ok": False, "reason": "empty_message"},
                )
                trace.mark_error(
                    error="empty_input",
                    final_result={
                        "mode": None,
                        "analysis_object": None,
                        "growth_card": None,
                        "response": response,
                    },
                )
                logger.warning("聊天输入为空：线程：%s 请求ID：%s", thread_id, request_id)
                return ChatResult(
                    thread_id=thread_id,
                    mode=None,
                    analysis_object=None,
                    growth_card=None,
                    response=response,
                )
            trace.end_step(validate_step_idx, output_payload={"ok": True})

            graph_step_idx = trace.start_step(
                name="普通对话",
                input_payload={
                    "thread_id": thread_id,
                    "user_input": message,
                    "book_title": book_title,
                    "author": author,
                    "mode_hint": mode,
                },
            )
            user = self._resolve_user(user_id)
            self.chat_repository.upsert_session(
                session_id=thread_id,
                user_id=user.id,
                title=build_session_title(message),
                book_title=book_title,
                author=author,
            )
            # 归档触发语在最小实现里优先切到显式归档，避免用户说“归档一下”却只得到普通闲聊回复。
            if self._should_archive_message(message):
                archive = self.archive_current_thread(
                    thread_id=thread_id,
                    book_title=book_title,
                    author=author,
                    request_id=request_id,
                    user_id=user.id,
                )
                response = (
                    f"已为你完成这次阶段性归档。\n\n"
                    f"{archive.title}\n\n"
                    f"{archive.content}"
                )
                trace.end_step(
                    graph_step_idx,
                    output_payload={
                        "archive_id": archive.id,
                        "archive_title": archive.title,
                        "object_name": archive.object_name,
                    },
                )
                trace.mark_success(
                    final_result={
                        "mode": None,
                        "analysis_object": None,
                        "growth_card": None,
                        "archive": archive.model_dump(mode="json"),
                        "response": response,
                    }
                )
                return ChatResult(
                    thread_id=thread_id,
                    mode=None,
                    analysis_object=None,
                    growth_card=None,
                    archive=archive,
                    response=response,
                )
            llm = self._resolve_llm_for_user(user.id)
            detected_mode = self._detect_turn_mode(message=message, mode=mode, llm=llm)
            prepared_state = self.chat_graph.prepare(
                {
                    "user_id": user.id,
                    "thread_id": thread_id,
                    "user_input": message,
                    "book_title": book_title,
                    "author": author,
                }
            )
            working_memory_log = prepared_state.get("working_memory_log", [])
            conversation_log = prepared_state.get("conversation_log", [])
            segment_id = prepared_state.get("segment_id")
            prompt_tokens = self._estimate_prompt_tokens(
                message=message,
                book_title=book_title,
                author=author,
                memory_log=working_memory_log,
                conversation_log=conversation_log,
            )
            started = perf_counter()
            response = llm.chat(
                user_input=message,
                book_title=book_title,
                author=author,
                memory_log=working_memory_log,
                conversation_log=conversation_log,
            )
            duration_ms = int((perf_counter() - started) * 1000)
            completion_tokens = self._estimate_tokens(response)
            self._append_conversation(thread_id, "user", message)
            self._append_conversation(thread_id, "assistant", response)
            persisted_turn = self._persist_chat_turn(
                thread_id=thread_id,
                user_id=user.id,
                user_message=message,
                assistant_message=response,
                mode=detected_mode.value if detected_mode else None,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                duration_ms=duration_ms,
                assistant_user_id=self.assistant_user_id_for_llm(llm),
            )
            if segment_id:
                self._dispatch_turn_memory_job(
                    user_id=user.id,
                    thread_id=thread_id,
                    segment_id=segment_id,
                    turn=persisted_turn,
                    user_input=message,
                    assistant_response=response,
                    llm=llm,
                )
            trace.end_step(
                graph_step_idx,
                output_payload={
                    "response": response,
                    "working_memory_sections": prepared_state.get("working_memory_sections", []),
                    "detected_mode": detected_mode.value if detected_mode else None,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "duration_ms": duration_ms,
                },
            )

            trace.mark_success(
                final_result={
                    "mode": None,
                    "analysis_object": None,
                    "growth_card": None,
                    "archive": None,
                    "response": response,
                }
            )

            logger.info(
                "聊天处理完成：线程：%s 请求ID：%s 模式：%s 有分析结果：%s 有成长卡片：%s 回复长度：%d 追踪ID：%s",
                thread_id,
                request_id,
                None,
                False,
                False,
                len(response),
                trace.trace_id,
            )
            return ChatResult(
                thread_id=thread_id,
                mode=None,
                analysis_object=None,
                growth_card=None,
                archive=None,
                response=response,
            )
        except Exception as exc:
            if graph_step_idx is not None:
                trace.end_step(graph_step_idx, error=str(exc))
            trace.mark_error(error=str(exc))
            logger.exception(
                "聊天处理失败：线程：%s 请求ID：%s 模式提示：%s 错误：%s",
                thread_id,
                request_id,
                mode,
                exc,
            )
            raise
        finally:
            reset_active_trace_collector(trace_token)
            self.trace_writer.write(trace)

    def stream_chat(
        self,
        *,
        thread_id: str,
        message: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
        request_id: str | None = None,
        user_id: str | None = None,
    ) -> Iterator[str]:
        """Stream a normal chat response and persist the completed turn."""
        logger.info(
            "开始流式处理聊天：线程：%s 请求ID：%s 模式提示：%s 消息长度：%d",
            thread_id,
            request_id,
            mode,
            len(message or ""),
        )

        trace = ChatTraceCollector(
            thread_id=thread_id,
            user_input=message or "",
            mode_hint=mode,
            request_id=request_id,
        )
        stream_step_idx: int | None = None

        try:
            validate_step_idx = trace.start_step(
                name="参数校验",
                input_payload={"thread_id": thread_id, "message": message},
            )
            if not message or not message.strip():
                response = "## 输入为空\n\n请输入要分析的阅读内容或问题。"
                trace.end_step(
                    validate_step_idx,
                    output_payload={"ok": False, "reason": "empty_message"},
                )
                trace.mark_error(
                    error="empty_input",
                    final_result={
                        "mode": None,
                        "analysis_object": None,
                        "growth_card": None,
                        "response": response,
                    },
                )
                logger.warning("流式聊天输入为空：线程：%s 请求ID：%s", thread_id, request_id)
                yield response
                return
            trace.end_step(validate_step_idx, output_payload={"ok": True})

            stream_step_idx = trace.start_step(
                name="WebSocket 普通对话",
                input_payload={
                    "thread_id": thread_id,
                    "user_input": message,
                    "book_title": book_title,
                    "author": author,
                    "mode_hint": mode,
                },
            )
            user = self._resolve_user(user_id)
            self.chat_repository.upsert_session(
                session_id=thread_id,
                user_id=user.id,
                title=build_session_title(message),
                book_title=book_title,
                author=author,
            )
            # WebSocket 与 HTTP 共用同一套归档触发语，避免不同入口产生不同语义。
            if self._should_archive_message(message):
                archive = self.archive_current_thread(
                    thread_id=thread_id,
                    book_title=book_title,
                    author=author,
                    request_id=request_id,
                    user_id=user.id,
                )
                response = (
                    f"已为你完成这次阶段性归档。\n\n"
                    f"{archive.title}\n\n"
                    f"{archive.content}"
                )
                self.last_stream_archives[thread_id] = archive
                trace.end_step(
                    stream_step_idx,
                    output_payload={
                        "archive_id": archive.id,
                        "archive_title": archive.title,
                        "object_name": archive.object_name,
                    },
                )
                trace.mark_success(
                    final_result={
                        "mode": None,
                        "analysis_object": None,
                        "growth_card": None,
                        "archive": archive.model_dump(mode="json"),
                        "response": response,
                    }
                )
                yield response
                return
            llm = self._resolve_llm_for_user(user.id)
            detected_mode = self._detect_turn_mode(message=message, mode=mode, llm=llm)
            prepared_state = self.chat_graph.prepare(
                {
                    "user_id": user.id,
                    "thread_id": thread_id,
                    "user_input": message,
                    "book_title": book_title,
                    "author": author,
                }
            )
            working_memory_log = prepared_state.get("working_memory_log", [])
            conversation_log = prepared_state.get("conversation_log", [])
            segment_id = prepared_state.get("segment_id")
            prompt_tokens = self._estimate_prompt_tokens(
                message=message,
                book_title=book_title,
                author=author,
                memory_log=working_memory_log,
                conversation_log=conversation_log,
            )
            response_parts: list[str] = []
            stream_fn = getattr(llm, "chat_stream", None)
            started = perf_counter()
            if callable(stream_fn):
                chunks = stream_fn(
                    user_input=message,
                    book_title=book_title,
                    author=author,
                    memory_log=working_memory_log,
                    conversation_log=conversation_log,
                )
            else:
                chunks = [
                    llm.chat(
                        user_input=message,
                        book_title=book_title,
                        author=author,
                        memory_log=working_memory_log,
                        conversation_log=conversation_log,
                    )
                ]

            for chunk in chunks:
                if not chunk:
                    continue
                response_parts.append(chunk)
                yield chunk

            response = "".join(response_parts)
            duration_ms = int((perf_counter() - started) * 1000)
            completion_tokens = self._estimate_tokens(response)
            self._append_conversation(thread_id, "user", message)
            self._append_conversation(thread_id, "assistant", response)
            persisted_turn = self._persist_chat_turn(
                thread_id=thread_id,
                user_id=user.id,
                user_message=message,
                assistant_message=response,
                mode=detected_mode.value if detected_mode else None,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                duration_ms=duration_ms,
                assistant_user_id=self.assistant_user_id_for_llm(llm),
            )
            if segment_id:
                self._dispatch_turn_memory_job(
                    user_id=user.id,
                    thread_id=thread_id,
                    segment_id=segment_id,
                    turn=persisted_turn,
                    user_input=message,
                    assistant_response=response,
                    llm=llm,
                )
            trace.end_step(
                stream_step_idx,
                output_payload={
                    "response": response,
                    "working_memory_sections": prepared_state.get("working_memory_sections", []),
                    "detected_mode": detected_mode.value if detected_mode else None,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "duration_ms": duration_ms,
                },
            )
            trace.mark_success(
                final_result={
                    "mode": None,
                    "analysis_object": None,
                    "growth_card": None,
                    "archive": None,
                    "response": response,
                }
            )

            logger.info(
                "流式聊天处理完成：线程：%s 请求ID：%s 回复长度：%d 追踪ID：%s",
                thread_id,
                request_id,
                len(response),
                trace.trace_id,
            )
        except Exception as exc:
            if stream_step_idx is not None:
                trace.end_step(stream_step_idx, error=str(exc))
            trace.mark_error(error=str(exc))
            logger.exception(
                "流式聊天处理失败：线程：%s 请求ID：%s 模式提示：%s 错误：%s",
                thread_id,
                request_id,
                mode,
                exc,
            )
            raise
        finally:
            self.trace_writer.write(trace)

    def generate_growth_card(
        self,
        *,
        thread_id: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
        request_id: str | None = None,
    ) -> ChatResult:
        """Summarize conversation since last archive and persist one growth card."""
        entries = self.conversation_logs.get(thread_id, [])
        start = self.last_card_offsets.get(thread_id, 0)
        segment = entries[start:]
        if not segment:
            response = "## 暂无可归档内容\n\n请先进行几轮对话，再生成成长卡片。"
            return ChatResult(thread_id=thread_id, mode=None, analysis_object=None, growth_card=None, response=response)

        source_text = "\n".join(f"{item.role}: {item.content}" for item in segment)
        logger.info(
            "开始生成成长卡片：线程：%s 请求ID：%s 对话条数：%d",
            thread_id,
            request_id,
            len(segment),
        )

        graph_input = {
            "thread_id": thread_id,
            "user_input": "请总结这一段聊天，生成一张成长卡片。",
            "source_text": source_text,
            "book_title": book_title,
            "author": author,
            "mode": mode,
            "messages": [HumanMessage(content=source_text)],
        }
        result = self.graph.invoke(
            graph_input,
            config={"configurable": {"thread_id": thread_id}},
        )
        raw_mode = result.get("mode")
        parsed_mode = ReadingMode(raw_mode) if raw_mode in {item.value for item in ReadingMode} else None
        analysis = (
            AnalysisObject.model_validate(result.get("analysis_object"))
            if result.get("analysis_object")
            else None
        )
        growth_card = (
            GrowthCard.model_validate(result.get("current_growth_card"))
            if result.get("current_growth_card")
            else None
        )
        response = result.get("final_response") or "系统未返回结果。"
        if growth_card:
            self.last_card_offsets[thread_id] = len(entries)

        return ChatResult(
            thread_id=thread_id,
            mode=parsed_mode,
            analysis_object=analysis,
            growth_card=growth_card,
            archive=None,
            response=response,
        )

    def archive_current_thread(
        self,
        *,
        thread_id: str,
        book_title: str | None = None,
        author: str | None = None,
        request_id: str | None = None,
        user_id: str | None = None,
    ) -> UserArchive:
        """Create one current-thread stage archive and persist it as user-level JSON."""
        user = self._resolve_user(user_id)
        messages = self.list_chat_messages(thread_id, user_id=user.id)
        if not messages:
            raise ValueError("当前会话还没有内容，无法归档。")

        segment = self.structured_memory_repo.get_or_create_open_segment(user_id=user.id, thread_id=thread_id)
        turns = self._list_segment_turns(thread_id=thread_id, segment=segment)
        if not turns:
            raise ValueError("当前阶段还没有形成完整对话，无法归档。")

        closed_segment = self.structured_memory_repo.close_segment(
            segment_id=segment.id,
            end_message_id=turns[-1].assistant_message.id if turns[-1].assistant_message else turns[-1].user_message.id,
            end_turn_index=turns[-1].turn_index,
            closed_by="manual_archive",
        )
        segment_messages = self._list_messages_for_turns(turns)
        source_session_title = self._resolve_thread_title(
            thread_id=thread_id,
            fallback_message=messages[0].content,
            user_id=user.id,
        )
        session_summary = self._build_session_summary(segment_messages)
        llm = self._resolve_llm_for_user(user.id)
        archive_content = self._build_archive_content(
            thread_id=thread_id,
            segment=closed_segment,
            turns=turns,
            book_title=book_title,
            author=author,
            llm=llm,
        )
        created_at = datetime.now(timezone.utc)
        archive_id = uuid4().hex
        archive = UserArchive(
            id=archive_id,
            user_id=user.id,
            source_session_id=thread_id,
            source_session_title=source_session_title,
            book_title=book_title,
            author=author,
            title=self._build_archive_title(source_session_title=source_session_title, created_at=created_at),
            content=archive_content,
            session_summary=session_summary,
            object_name=self.archive_storage.build_object_name(
                user_id=user.id,
                archive_id=archive_id,
                created_at=created_at,
            ),
            storage_backend=self.archive_storage.backend,
            url=None,
            source_segment_id=closed_segment.id,
            segment_end_turn_index=closed_segment.end_turn_index or turns[-1].turn_index,
            archive_kind="manual",
            created_at=created_at,
        )
        persisted = self.archive_storage.save_archive(archive)
        logger.info(
            "当前会话归档完成：线程：%s 请求ID：%s 归档ID：%s 对象：%s",
            thread_id,
            request_id,
            persisted.id,
            persisted.object_name,
        )
        return persisted

    def get_thread_memory(self, thread_id: str, limit: int | None = None) -> list[str]:
        """Get thread-level memory summary lines."""
        memory = self.memory_repo.get_memories(thread_id, limit=limit)
        logger.info(
            "读取会话记忆：线程：%s 限制：%s 数量：%d",
            thread_id,
            limit,
            len(memory),
        )
        return memory

    def get_thread_cards(self, thread_id: str) -> list[GrowthCard]:
        """Get persisted growth cards under one thread."""
        cards = self.card_repo.list_cards(thread_id)
        logger.info("读取成长卡片：线程：%s 数量：%d", thread_id, len(cards))
        return cards

    def _append_conversation(self, thread_id: str, role: str, content: str) -> None:
        entries = self.conversation_logs.setdefault(thread_id, [])
        entries.append(ConversationEntry(role=role, content=content))

    def _persist_chat_turn(
        self,
        *,
        thread_id: str,
        user_id: str,
        user_message: str,
        assistant_message: str,
        mode: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        duration_ms: int = 0,
        assistant_user_id: str | None = None,
    ) -> ChatTurnRecord:
        user_record = self.chat_repository.append_message(
            session_id=thread_id,
            user_id=user_id,
            role="user",
            content=user_message,
        )
        total_tokens = max(0, int(prompt_tokens or 0)) + max(0, int(completion_tokens or 0))
        assistant_record = self.chat_repository.append_message(
            session_id=thread_id,
            user_id=assistant_user_id or self.assistant_user_id,
            role="assistant",
            content=assistant_message,
            mode=mode,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            duration_ms=duration_ms,
        )
        turns = self.chat_repository.list_session_turns(session_id=thread_id)
        if turns:
            return turns[-1]
        return ChatTurnRecord(
            session_id=thread_id,
            turn_index=1,
            user_message=user_record,
            assistant_message=assistant_record,
            mode=mode,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            duration_ms=duration_ms,
            created_at=assistant_record.created_at,
        )

    def _dispatch_turn_memory_job(
        self,
        *,
        user_id: str,
        thread_id: str,
        segment_id: str,
        turn: ChatTurnRecord,
        user_input: str,
        assistant_response: str,
        llm: ReadingCoachLLM,
    ) -> None:
        # 记忆评估和阶段总结不阻塞主对话链路；失败只记日志，不影响用户回复。
        memory_pipeline = build_memory_pipeline(
            MemoryPipelineNodes(
                llm=llm,
                structured_memory_repo=self.structured_memory_repo,
                chat_repository=self.chat_repository,
            )
        )
        self.memory_job_runner.submit(
            lambda: memory_pipeline.invoke(
                {
                    "user_id": user_id,
                    "thread_id": thread_id,
                    "segment_id": segment_id,
                    "turn_index": turn.turn_index,
                    "user_message_id": turn.user_message.id,
                    "assistant_message_id": turn.assistant_message.id if turn.assistant_message else "",
                    "user_input": user_input,
                    "assistant_response": assistant_response,
                }
            )
        )

    def _list_segment_turns(self, *, thread_id: str, segment: MemorySegment) -> list[ChatTurnRecord]:
        turns = self.chat_repository.list_session_turns(session_id=thread_id)
        end_turn_index = segment.end_turn_index or turns[-1].turn_index if turns else segment.start_turn_index - 1
        return [
            turn
            for turn in turns
            if segment.start_turn_index <= turn.turn_index <= end_turn_index
        ]

    @staticmethod
    def _list_messages_for_turns(turns: list[ChatTurnRecord]) -> list[ChatMessageRecord]:
        messages: list[ChatMessageRecord] = []
        for turn in turns:
            messages.append(turn.user_message)
            if turn.assistant_message is not None:
                messages.append(turn.assistant_message)
        return messages

    def _detect_turn_mode(
        self,
        *,
        message: str,
        mode: str | None,
        llm: ReadingCoachLLM | None = None,
    ) -> ReadingMode | None:
        if mode:
            try:
                return ReadingMode(mode)
            except ValueError:
                logger.warning("未知模式提示，跳过后台模式记录：%s", mode)
                return None
        try:
            return (llm or self.llm).classify_mode(user_input=message, source_text=message)
        except Exception as exc:
            logger.warning("后台统计模式识别失败，继续普通聊天：%s", exc)
            return None

    @staticmethod
    def _should_archive_message(message: str) -> bool:
        normalized = (message or "").strip()
        if not normalized:
            return False
        archive_phrases = (
            "归档一下",
            "帮我归档",
            "把这个想法归档",
            "把这个归档",
            "沉淀一下",
            "帮我沉淀",
            "生成阶段性总结",
            "做个阶段性总结",
            "做一个阶段性总结",
            "总结一下这个想法",
            "把这个想法记下来",
        )
        return any(phrase in normalized for phrase in archive_phrases)

    def _resolve_thread_title(self, *, thread_id: str, fallback_message: str, user_id: str) -> str:
        for session in self.chat_repository.list_sessions(user_id=user_id):
            if session.id == thread_id:
                return session.title
        return build_session_title(fallback_message)

    @staticmethod
    def _build_archive_title(*, source_session_title: str, created_at: datetime) -> str:
        return f"阶段性归档 · {created_at:%m-%d} · {source_session_title[:20]}"

    @staticmethod
    def _build_session_summary(messages: list[ChatMessageRecord]) -> str:
        # 这份上下文直接进入归档列表，后续用户能判断“这条想法当时是从哪段对话里长出来的”。
        lines = [f"{message.role}: {message.content}" for message in messages[-12:]]
        return "\n".join(lines)

    def _build_archive_content(
        self,
        *,
        thread_id: str,
        segment: MemorySegment,
        turns: list[ChatTurnRecord],
        book_title: str | None,
        author: str | None,
        llm: ReadingCoachLLM,
    ) -> str:
        phase_memories = self.structured_memory_repo.list_phase_memories(segment_id=segment.id)
        last_phase_end = max((item.end_turn_index for item in phase_memories), default=segment.start_turn_index - 1)
        tail_turns = [turn for turn in turns if turn.turn_index > last_phase_end]
        try:
            summary = llm.summarize_manual_archive(
                phase_memory_summaries=[item.summary for item in phase_memories],
                recent_turns=[
                    f"user: {turn.user_message.content}\nassistant: {turn.assistant_message.content if turn.assistant_message else ''}".rstrip()
                    for turn in tail_turns[-6:]
                ],
                book_title=book_title,
                author=author,
            ).strip()
            messages = self._list_messages_for_turns(turns)
            # Mock LLM 会复述提示词；真实模型也可能跑偏。归档必须含有会话材料，否则回退到规则摘要。
            if self._archive_summary_uses_conversation(summary=summary, messages=messages):
                return summary
            logger.warning("归档总结未包含会话材料，回退到规则摘要：线程：%s", thread_id)
        except Exception as exc:
            logger.warning("归档总结调用模型失败，回退到规则摘要：线程：%s 错误：%s", thread_id, exc)
        return self._build_rule_archive_content(self._list_messages_for_turns(turns))

    @staticmethod
    def _archive_summary_uses_conversation(*, summary: str, messages: list[ChatMessageRecord]) -> bool:
        user_messages = [message.content for message in messages if message.role == "user"]
        for content in user_messages:
            meaningful_chars = [char for char in content if "\u4e00" <= char <= "\u9fff"]
            meaningful_text = "".join(meaningful_chars)
            # 单字太容易误判，连续双字更能证明模型确实引用了本轮会话材料。
            two_char_terms = {
                meaningful_text[index:index + 2]
                for index in range(max(0, len(meaningful_text) - 1))
            }
            if two_char_terms and any(term in summary for term in two_char_terms):
                return True
        return False

    @staticmethod
    def _build_rule_archive_content(messages: list[ChatMessageRecord]) -> str:
        user_messages = [message.content for message in messages if message.role == "user"]
        latest = user_messages[-1] if user_messages else messages[-1].content
        return f"这次对话沉淀下来的阶段性想法是：{latest}"

    @staticmethod
    def _estimate_tokens(text: str | None) -> int:
        if not text:
            return 0
        cjk_count = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
        ascii_word_count = 0
        in_word = False
        for char in text:
            if char.isascii() and char.isalnum():
                if not in_word:
                    ascii_word_count += 1
                in_word = True
            else:
                in_word = False
        punctuation_budget = max(0, len(text) - cjk_count) // 12
        return max(1, cjk_count + ascii_word_count + punctuation_budget)

    def _estimate_prompt_tokens(
        self,
        *,
        message: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> int:
        prompt_parts = [
            message or "",
            book_title or "",
            author or "",
            "\n".join(memory_log),
            "\n".join(conversation_log),
        ]
        return self._estimate_tokens("\n".join(prompt_parts))



