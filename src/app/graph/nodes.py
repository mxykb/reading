from __future__ import annotations

import re
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import RunnableConfig

from app.domain.enums import ReadingMode, VALID_READING_MODES
from app.domain.models import AnalysisObject, GrowthCard
from app.llm.client import ReadingCoachLLM
from app.memory.repository import GrowthCardRepository, LongTermRepository, MemoryRepository
from app.services.render_service import RenderService
from app.utils.ids import generate_card_id
from app.utils.logging import get_logger
from app.utils.time import utc_now

logger = get_logger(__name__)


class GraphNodes:
    """StateGraph 节点集合。

    每个公开方法对应图中的一个节点，返回值是对 state 的增量更新。
    """

    def __init__(
        self,
        *,
        llm: ReadingCoachLLM,
        memory_repo: MemoryRepository,
        card_repo: GrowthCardRepository,
        long_term_repo: LongTermRepository,
        renderer: RenderService,
        max_memory_items: int = 12,
    ) -> None:
        # 模型调用入口：分类与结构化分析都通过它完成。
        self.llm = llm
        # 会话内记忆仓储：为 history_qa 提供上下文。
        self.memory_repo = memory_repo
        # 成长卡片仓储：用于查询 thread 下沉淀结果。
        self.card_repo = card_repo
        # 长期沉淀扩展接口：后续可替换成 DB/向量库。
        self.long_term_repo = long_term_repo
        # markdown 渲染服务。
        self.renderer = renderer
        # 每轮分析最多读取的历史摘要条数。
        self.max_memory_items = max_memory_items

    def normalize_input(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """输入归一化：清洗文本、补全 source_text、解析 thread_id。"""
        try:
            # 1) 优先使用 user_input；为空时回退到 messages 的最后一条。
            user_input = (state.get("user_input") or "").strip()
            if not user_input:
                user_input = self._extract_last_message_content(state.get("messages", []))

            # 2) source_text 缺失时，默认沿用 user_input。
            source_text = (state.get("source_text") or user_input).strip()
            cleaned_input = self._clean_text(user_input)
            cleaned_source = self._clean_text(source_text)

            if not cleaned_input:
                return {
                    "error": "请输入要分析的内容（例如摘抄、章节文本或你的问题）。",
                }

            book_title = state.get("book_title")
            if not book_title:
                extracted = self._extract_book_title(cleaned_input)
                if extracted:
                    book_title = extracted

            # 3) 返回统一后的基础字段，供后续节点使用。
            return {
                "thread_id": self._resolve_thread_id(state, config),
                "user_input": cleaned_input,
                "source_text": cleaned_source,
                "book_title": book_title,
                "author": state.get("author"),
                "error": None,
            }
        except Exception as exc:  # pragma: no cover - 兜底
            logger.exception("normalize_input failed: %s", exc)
            return {"error": f"输入规范化失败：{exc}"}

    def classify_mode(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """模式识别：显式 mode > 启发式 > LLM 分类。"""
        from app.graph.routing import heuristic_classify_mode

        try:
            # 1) 显式 mode 优先。
            explicit_mode = state.get("mode")
            if explicit_mode:
                if explicit_mode not in VALID_READING_MODES:
                    return {"error": f"不支持的 mode: {explicit_mode}"}
                return {"mode": explicit_mode}

            # 2) 启发式规则先判定，减少不必要模型调用。
            source_text = state.get("source_text", "")
            user_input = state.get("user_input", "")
            merged_text = f"{user_input}\n{source_text}".strip()
            heuristic_mode = heuristic_classify_mode(merged_text)
            if heuristic_mode is not None:
                return {"mode": heuristic_mode.value}

            # 3) 启发式无法命中时，回退到 LLM 分类。
            inferred_mode = self.llm.classify_mode(user_input=user_input, source_text=source_text)
            return {"mode": inferred_mode.value}
        except Exception as exc:
            logger.exception("classify_mode failed: %s", exc)
            return {"error": f"模式识别失败：{exc}"}

    def excerpt_reflection_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """摘抄反思模式节点。"""
        return self._run_analysis(state, ReadingMode.excerpt_reflection)

    def chapter_deep_read_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """章节精读模式节点。"""
        return self._run_analysis(state, ReadingMode.chapter_deep_read)

    def book_review_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """整书复盘模式节点。"""
        return self._run_analysis(state, ReadingMode.book_review)

    def history_qa_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """会话历史问答节点：先注入历史摘要，再执行统一分析。"""
        thread_id = self._resolve_thread_id(state, config)
        memory_log = self.memory_repo.get_memories(thread_id, limit=self.max_memory_items)
        if not memory_log:
            memory_log = ["暂无历史成长记录，请先进行一次摘抄反思或章节精读。"]

        next_state = dict(state)
        next_state["session_memory_log"] = memory_log
        next_state["thread_id"] = thread_id
        return self._run_analysis(next_state, ReadingMode.history_qa)

    def build_growth_card_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """将 AnalysisObject 转为可沉淀的 GrowthCard。"""
        try:
            analysis_raw = state.get("analysis_object")
            if not analysis_raw:
                return {"error": "缺少分析结果，无法生成成长卡片。"}

            # 关键步骤：先做 schema 校验，再生成卡片与 ID/时间戳。
            analysis = AnalysisObject.model_validate(analysis_raw)
            thread_id = self._resolve_thread_id(state, config)
            card = GrowthCard(
                id=generate_card_id(),
                thread_id=thread_id,
                mode=analysis.mode,
                book_title=state.get("book_title"),
                author=state.get("author"),
                title=analysis.card_title,
                summary=analysis.card_summary,
                core_points=analysis.core_points,
                growth_themes=analysis.growth_themes,
                reflection_questions=analysis.reflection_questions,
                micro_action=analysis.micro_action,
                created_at=utc_now(),
            )
            return {"current_growth_card": card.model_dump(mode="json")}
        except Exception as exc:
            logger.exception("build_growth_card_node failed: %s", exc)
            return {"error": f"成长卡片生成失败：{exc}"}

    def update_memory_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """同步写入卡片仓储与会话记忆摘要。"""
        try:
            thread_id = self._resolve_thread_id(state, config)
            card_raw = state.get("current_growth_card")
            if not card_raw:
                return {"error": "缺少成长卡片，无法写入记忆。"}

            card = GrowthCard.model_validate(card_raw)
            # 1) 落库到卡片仓储。
            self.card_repo.add_card(card)
            # 2) 若长期仓储不是同一个对象，再额外写入长期沉淀。
            if self.long_term_repo is not self.card_repo:
                self.long_term_repo.save_growth_card(card)

            # 3) 将卡片摘要写入会话记忆，供 history_qa 读取。
            summary_line = f"{card.created_at.isoformat()} | {card.title} | {card.summary}"
            self.memory_repo.append_memory(thread_id, summary_line)
            memory_log = self.memory_repo.get_memories(thread_id, limit=self.max_memory_items)
            return {"session_memory_log": memory_log}
        except Exception as exc:
            logger.exception("update_memory_node failed: %s", exc)
            return {"error": f"会话记忆写入失败：{exc}"}

    def render_response_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """将结构化结果渲染为 markdown 并回写 AIMessage。"""
        try:
            analysis_raw = state.get("analysis_object")
            if not analysis_raw:
                return {"error": "缺少分析结果，无法渲染响应。"}

            analysis = AnalysisObject.model_validate(analysis_raw)
            card_raw = state.get("current_growth_card")
            card = GrowthCard.model_validate(card_raw) if card_raw else None

            final_response = self.renderer.render_markdown(analysis, card)
            return {
                "final_response": final_response,
                "messages": [AIMessage(content=final_response)],
            }
        except Exception as exc:
            logger.exception("render_response_node failed: %s", exc)
            return {"error": f"响应渲染失败：{exc}"}

    def error_handler_node(self, state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
        """统一错误出口：输出友好提示文本。"""
        error = state.get("error") or "系统繁忙，请稍后重试。"
        message = "\n".join(
            [
                "## 处理失败",
                "",
                error,
                "",
                "你可以换一种表达方式再试一次，或显式传入 mode。",
            ]
        )
        return {"final_response": message}

    def _run_analysis(self, state: dict[str, Any], mode: ReadingMode) -> dict[str, Any]:
        """公共分析执行逻辑：加载记忆 -> LLM 分析 -> 标准化输出。"""
        try:
            memory_log = state.get("session_memory_log")
            if not isinstance(memory_log, list):
                thread_id = state.get("thread_id", "")
                memory_log = self.memory_repo.get_memories(thread_id, limit=self.max_memory_items) if thread_id else []

            analysis = self.llm.analyze(
                mode=mode,
                user_input=state.get("user_input", ""),
                source_text=state.get("source_text", ""),
                book_title=state.get("book_title"),
                author=state.get("author"),
                memory_log=memory_log,
            )
            return {
                "mode": mode.value,
                "analysis_object": analysis.model_dump(mode="json"),
                "session_memory_log": memory_log,
                "error": None,
            }
        except Exception as exc:
            logger.exception("analysis node failed: %s", exc)
            return {"error": f"模型分析失败：{exc}"}

    @staticmethod
    def _clean_text(text: str) -> str:
        """统一空白字符，减少输入噪声。"""
        text = text.replace("\u3000", " ")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def _extract_book_title(text: str) -> str | None:
        """从《书名》格式中提取书名。"""
        match = re.search(r"《([^》]+)》", text)
        return match.group(1).strip() if match else None

    @staticmethod
    def _extract_last_message_content(messages: list[BaseMessage]) -> str:
        """兜底读取 messages 里最后一条文本内容。"""
        if not messages:
            return ""
        last = messages[-1]
        content = getattr(last, "content", "")
        return content if isinstance(content, str) else str(content)

    @staticmethod
    def _resolve_thread_id(state: dict[str, Any], config: RunnableConfig | None) -> str:
        """解析 thread_id：state > config > 默认值。"""
        thread_id = state.get("thread_id")
        if thread_id:
            return thread_id

        if config:
            configurable = config.get("configurable") or {}
            config_thread_id = configurable.get("thread_id")
            if config_thread_id:
                return str(config_thread_id)

        return "default-thread"
