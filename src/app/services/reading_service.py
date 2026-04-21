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
    """`/chat` 业务层返回对象，供 API 层统一映射。"""

    # 当前会话线程 ID（LangGraph checkpointer 键）。
    thread_id: str
    # 本轮识别出的模式，异常或空输入时可能为 None。
    mode: ReadingMode | None
    # 统一结构化分析对象。
    analysis_object: AnalysisObject | None
    # 本轮沉淀出的成长卡片。
    growth_card: GrowthCard | None
    # 前端可直接渲染的 markdown 文本。
    response: str


class ReadingService:
    """读书助手核心服务：封装图执行、结果转换与记忆查询。"""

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
        # 基础依赖默认使用 InMemory，便于本地 MVP 快速运行。
        self.memory_repo = memory_repo or InMemoryMemoryRepository()
        self.card_repo = card_repo or InMemoryGrowthCardRepository()
        self.long_term_repo = long_term_repo or self.card_repo
        self.renderer = renderer or RenderService()
        # 未注入时按环境变量构建 LLM 客户端（registry/mock）。
        self.llm = llm or create_llm_client()
        # checkpointer 负责 thread_id 维度的图状态持久化。
        self.checkpointer = checkpointer or MemorySaver()

        # 将节点依赖装配到图里，并编译出可调用的 LangGraph runnable。
        nodes = GraphNodes(
            llm=self.llm,
            memory_repo=self.memory_repo,
            card_repo=self.card_repo,
            long_term_repo=self.long_term_repo,
            renderer=self.renderer,
        )
        self.graph = build_reading_graph(nodes, checkpointer=self.checkpointer)

        logger.info(
            "service.init llm=%s memory_repo=%s card_repo=%s long_term_repo=%s checkpointer=%s",
            type(self.llm).__name__,
            type(self.memory_repo).__name__,
            type(self.card_repo).__name__,
            type(self.long_term_repo).__name__,
            type(self.checkpointer).__name__,
        )

    def chat(
        self,
        *,
        thread_id: str,
        message: str,
        book_title: str | None = None,
        author: str | None = None,
        mode: str | None = None,
    ) -> ChatResult:
        logger.info(
            "service.chat.start thread_id=%s mode_hint=%s message_len=%d",
            thread_id,
            mode,
            len(message or ""),
        )

        # 入口兜底：避免空输入直接进入图造成无效调用。
        if not message or not message.strip():
            logger.warning("service.chat.empty_input thread_id=%s", thread_id)
            return ChatResult(
                thread_id=thread_id,
                mode=None,
                analysis_object=None,
                growth_card=None,
                response="## 输入为空\n\n请输入要分析的阅读内容或问题。",
            )

        try:
            # 1) 组装图输入，messages 同步保留给 LangGraph 会话历史。
            graph_input = {
                "thread_id": thread_id,
                "user_input": message,
                "source_text": message,
                "book_title": book_title,
                "author": author,
                "mode": mode,
                "messages": [HumanMessage(content=message)],
            }

            logger.info(
                "service.chat.invoke_graph thread_id=%s has_book=%s has_author=%s",
                thread_id,
                bool(book_title),
                bool(author),
            )
            # 2) 通过 configurable.thread_id 绑定 checkpointer 会话上下文。
            result = self.graph.invoke(
                graph_input,
                config={"configurable": {"thread_id": thread_id}},
            )

            logger.info(
                "service.chat.graph_done thread_id=%s state_keys=%s",
                thread_id,
                sorted(result.keys()),
            )

            # 3) 将图 state 中的原始 dict 转为强类型对象，便于 API 层直接使用。
            raw_mode = result.get("mode")
            parsed_mode = (
                ReadingMode(raw_mode)
                if raw_mode in {item.value for item in ReadingMode}
                else None
            )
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

            logger.info(
                "service.chat.done thread_id=%s mode=%s has_analysis=%s has_card=%s response_len=%d",
                thread_id,
                parsed_mode.value if parsed_mode else None,
                analysis is not None,
                growth_card is not None,
                len(response),
            )
            return ChatResult(
                thread_id=thread_id,
                mode=parsed_mode,
                analysis_object=analysis,
                growth_card=growth_card,
                response=response,
            )
        except Exception as exc:
            logger.exception(
                "service.chat.failed thread_id=%s mode_hint=%s error=%s",
                thread_id,
                mode,
                exc,
            )
            raise

    def get_thread_memory(self, thread_id: str, limit: int | None = None) -> list[str]:
        """查询 thread 级会话记忆摘要。"""
        memory = self.memory_repo.get_memories(thread_id, limit=limit)
        logger.info(
            "service.memory.fetch thread_id=%s limit=%s count=%d",
            thread_id,
            limit,
            len(memory),
        )
        return memory

    def get_thread_cards(self, thread_id: str) -> list[GrowthCard]:
        """查询 thread 级成长卡片沉淀。"""
        cards = self.card_repo.list_cards(thread_id)
        logger.info("service.cards.fetch thread_id=%s count=%d", thread_id, len(cards))
        return cards
