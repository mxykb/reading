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

logger = get_logger(__name__)


@dataclass
class ChatResult:
    thread_id: str
    mode: ReadingMode | None
    analysis_object: AnalysisObject | None
    growth_card: GrowthCard | None
    response: str


class ReadingService:
    def __init__(
        self,
        *,
        llm: ReadingCoachLLM | None = None,
        memory_repo: MemoryRepository | None = None,
        card_repo: GrowthCardRepository | None = None,
        long_term_repo: LongTermRepository | None = None,
        renderer: RenderService | None = None,
        checkpointer: Any | None = None,
    ) -> None:
        self.memory_repo = memory_repo or InMemoryMemoryRepository()
        self.card_repo = card_repo or InMemoryGrowthCardRepository()
        self.long_term_repo = long_term_repo or self.card_repo
        self.renderer = renderer or RenderService()
        self.llm = llm or create_llm_client()
        self.checkpointer = checkpointer or MemorySaver()

        nodes = GraphNodes(
            llm=self.llm,
            memory_repo=self.memory_repo,
            card_repo=self.card_repo,
            long_term_repo=self.long_term_repo,
            renderer=self.renderer,
        )
        self.graph = build_reading_graph(nodes, checkpointer=self.checkpointer)

    def chat(
        self,
        *,
        thread_id: str,
        message: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
    ) -> ChatResult:
        if not message or not message.strip():
            return ChatResult(
                thread_id=thread_id,
                mode=None,
                analysis_object=None,
                growth_card=None,
                response="## 输入为空\n\n请输入要分析的阅读内容或问题。",
            )

        graph_input = {
            "thread_id": thread_id,
            "user_input": message,
            "source_text": message,
            "book_title": book_title,
            "author": author,
            "mode": mode,
            "messages": [HumanMessage(content=message)],
        }
        result = self.graph.invoke(
            graph_input,
            config={"configurable": {"thread_id": thread_id}},
        )

        raw_mode = result.get("mode")
        parsed_mode = ReadingMode(raw_mode) if raw_mode in {m.value for m in ReadingMode} else None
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

        return ChatResult(
            thread_id=thread_id,
            mode=parsed_mode,
            analysis_object=analysis,
            growth_card=growth_card,
            response=response,
        )

    def get_thread_memory(self, thread_id: str, limit: int | None = None) -> list[str]:
        return self.memory_repo.get_memories(thread_id, limit=limit)

    def get_thread_cards(self, thread_id: str) -> list[GrowthCard]:
        return self.card_repo.list_cards(thread_id)
