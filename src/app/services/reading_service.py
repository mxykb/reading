from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject, GrowthCard
from app.graph.builder import build_reading_graph
from app.graph.nodes import GraphNodes
from app.llm.client import ReadingCoachLLM, create_llm_client
from app.memory.inmemory import InMemoryGrowthCardRepository, InMemoryMemoryRepository
from app.memory.repository import GrowthCardRepository, LongTermRepository, MemoryRepository
from app.services.render_service import RenderService
from app.utils.logging import get_logger
from app.utils.tracing import (
    ChatTraceCollector,
    SessionTraceWriter,
    reset_active_trace_collector,
    set_active_trace_collector,
)

logger = get_logger(__name__)


@dataclass
class ChatResult:
    """Service-layer return object for `/chat`."""

    thread_id: str
    mode: ReadingMode | None
    analysis_object: AnalysisObject | None
    growth_card: GrowthCard | None
    response: str


class ReadingService:
    """Core reading assistant service for graph execution and memory access."""

    def __init__(
        self,
        *,
        llm: ReadingCoachLLM | None = None,
        memory_repo: MemoryRepository | None = None,
        card_repo: GrowthCardRepository | None = None,
        long_term_repo: LongTermRepository | None = None,
        renderer: RenderService | None = None,
        checkpointer: Any | None = None,
        trace_writer: SessionTraceWriter | None = None,
    ) -> None:
        # In-memory defaults keep MVP easy to run while preserving repository abstraction.
        self.memory_repo = memory_repo or InMemoryMemoryRepository()
        self.card_repo = card_repo or InMemoryGrowthCardRepository()
        self.long_term_repo = long_term_repo or self.card_repo
        self.renderer = renderer or RenderService()
        self.llm = llm or create_llm_client()
        # LangGraph checkpointer persists thread-scoped state.
        self.checkpointer = checkpointer or MemorySaver()
        # Session trace writer persists human-readable records by thread_id.
        self.trace_writer = trace_writer or SessionTraceWriter()

        nodes = GraphNodes(
            llm=self.llm,
            memory_repo=self.memory_repo,
            card_repo=self.card_repo,
            long_term_repo=self.long_term_repo,
            renderer=self.renderer,
        )
        self.graph = build_reading_graph(nodes, checkpointer=self.checkpointer)

        logger.info(
            "service.init llm=%s memory_repo=%s card_repo=%s long_term_repo=%s checkpointer=%s trace_writer=%s",
            type(self.llm).__name__,
            type(self.memory_repo).__name__,
            type(self.card_repo).__name__,
            type(self.long_term_repo).__name__,
            type(self.checkpointer).__name__,
            type(self.trace_writer).__name__,
        )

    def chat(
        self,
        *,
        thread_id: str,
        message: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
        request_id: str | None = None,
    ) -> ChatResult:
        logger.info(
            "service.chat.start thread_id=%s request_id=%s mode_hint=%s message_len=%d",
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
                name="service.validate_input",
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
                logger.warning("service.chat.empty_input thread_id=%s request_id=%s", thread_id, request_id)
                return ChatResult(
                    thread_id=thread_id,
                    mode=None,
                    analysis_object=None,
                    growth_card=None,
                    response=response,
                )
            trace.end_step(validate_step_idx, output_payload={"ok": True})

            graph_input = {
                "thread_id": thread_id,
                "user_input": message,
                "source_text": message,
                "book_title": book_title,
                "author": author,
                "mode": mode,
                "messages": [HumanMessage(content=message)],
            }

            graph_step_idx = trace.start_step(
                name="service.graph_invoke",
                input_payload={
                    "thread_id": thread_id,
                    "user_input": message,
                    "source_text": message,
                    "book_title": book_title,
                    "author": author,
                    "mode": mode,
                },
            )
            logger.info(
                "service.chat.invoke_graph thread_id=%s request_id=%s has_book=%s has_author=%s",
                thread_id,
                request_id,
                bool(book_title),
                bool(author),
            )
            result = self.graph.invoke(
                graph_input,
                config={"configurable": {"thread_id": thread_id}},
            )
            trace.end_step(
                graph_step_idx,
                output_payload={"state_keys": sorted(result.keys())},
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

            trace.mark_success(
                final_result={
                    "mode": parsed_mode.value if parsed_mode else None,
                    "analysis_object": analysis.model_dump(mode="json") if analysis else None,
                    "growth_card": growth_card.model_dump(mode="json") if growth_card else None,
                    "response": response,
                }
            )

            logger.info(
                "service.chat.done thread_id=%s request_id=%s mode=%s has_analysis=%s has_card=%s response_len=%d trace_id=%s",
                thread_id,
                request_id,
                parsed_mode.value if parsed_mode else None,
                analysis is not None,
                growth_card is not None,
                len(response),
                trace.trace_id,
            )
            return ChatResult(
                thread_id=thread_id,
                mode=parsed_mode,
                analysis_object=analysis,
                growth_card=growth_card,
                response=response,
            )
        except Exception as exc:
            if graph_step_idx is not None:
                trace.end_step(graph_step_idx, error=str(exc))
            trace.mark_error(error=str(exc))
            logger.exception(
                "service.chat.failed thread_id=%s request_id=%s mode_hint=%s error=%s",
                thread_id,
                request_id,
                mode,
                exc,
            )
            raise
        finally:
            reset_active_trace_collector(trace_token)
            self.trace_writer.write(trace)

    def get_thread_memory(self, thread_id: str, limit: int | None = None) -> list[str]:
        """Get thread-level memory summary lines."""
        memory = self.memory_repo.get_memories(thread_id, limit=limit)
        logger.info(
            "service.memory.fetch thread_id=%s limit=%s count=%d",
            thread_id,
            limit,
            len(memory),
        )
        return memory

    def get_thread_cards(self, thread_id: str) -> list[GrowthCard]:
        """Get persisted growth cards under one thread."""
        cards = self.card_repo.list_cards(thread_id)
        logger.info("service.cards.fetch thread_id=%s count=%d", thread_id, len(cards))
        return cards

