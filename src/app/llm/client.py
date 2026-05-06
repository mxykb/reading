from __future__ import annotations

import os
from dataclasses import dataclass
from collections.abc import Callable, Iterator
from time import sleep
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.config_utils import get_llm_provider_config
from app.domain.enums import ReadingMode
from app.domain.models import (
    AnalysisObject,
    KeyConcept,
    PhaseMemorySummaryResult,
    TurnMemoryEvaluationResult,
)
from app.llm.factory import LLMFactory
from app.llm.parser import parse_analysis_object
from app.llm.prompts import PromptManager
from app.utils.logging import get_logger
from app.utils.tracing import get_active_trace_collector

logger = get_logger(__name__)
ModelT = TypeVar("ModelT", bound=BaseModel)

TRANSIENT_LLM_ERROR_KEYWORDS = (
    "connection error",
    "connect error",
    "connection reset",
    "connection aborted",
    "timed out",
    "timeout",
    "temporarily unavailable",
)


def _is_transient_llm_error(exc: Exception) -> bool:
    exc_name = type(exc).__name__.lower()
    message = str(exc).lower()
    if "connection" in exc_name or "timeout" in exc_name:
        return True
    return any(keyword in message for keyword in TRANSIENT_LLM_ERROR_KEYWORDS)


class ClassificationResult(BaseModel):
    """Structured output for mode classification."""

    mode: ReadingMode


class ReadingCoachLLM(Protocol):
    """Minimal LLM contract used by graph nodes."""

    def chat(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> str:
        ...

    def chat_stream(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> Iterator[str]:
        ...

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        ...

    def analyze(
        self,
        *,
        mode: ReadingMode,
        user_input: str,
        source_text: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
    ) -> AnalysisObject:
        ...

    def evaluate_turn_memory(
        self,
        *,
        user_input: str,
        assistant_response: str,
        segment_context: list[str],
        long_term_facts: list[str],
    ) -> TurnMemoryEvaluationResult:
        ...

    def summarize_phase_memory(self, *, turns: list[str]) -> PhaseMemorySummaryResult:
        ...

    def summarize_manual_archive(
        self,
        *,
        phase_memory_summaries: list[str],
        recent_turns: list[str],
        book_title: str | None,
        author: str | None,
    ) -> str:
        ...


class RegistryReadingCoachLLM:
    """Real model client based on registry-provided ChatModel."""

    def __init__(
        self,
        *,
        llm: Any,
        prompt_manager: PromptManager | None = None,
        connection_retry_attempts: int = 2,
        retry_delay_seconds: float = 0.5,
    ) -> None:
        # Prompt manager handles loading and rendering prompt templates.
        self.prompt_manager = prompt_manager or PromptManager()
        # Concrete LangChain chat model, e.g. Qwen/DeepSeek OpenAI-compatible model.
        self.model = llm
        self.connection_retry_attempts = max(1, connection_retry_attempts)
        self.retry_delay_seconds = max(0.0, retry_delay_seconds)

        model_name = getattr(llm, "model_name", None) or getattr(llm, "model", None)
        logger.info(
            "初始化模型客户端：模型类：%s 模型名：%s",
            type(llm).__name__,
            model_name,
        )

    def _invoke_with_connection_retry(self, action: Callable[[], Any], *, operation: str) -> Any:
        for attempt in range(1, self.connection_retry_attempts + 1):
            try:
                return action()
            except Exception as exc:
                if attempt >= self.connection_retry_attempts or not _is_transient_llm_error(exc):
                    raise
                logger.warning(
                    "模型连接失败，准备重试：操作：%s 尝试：%d/%d 错误：%s",
                    operation,
                    attempt + 1,
                    self.connection_retry_attempts,
                    exc,
                )
                if self.retry_delay_seconds > 0:
                    sleep(self.retry_delay_seconds)
        raise RuntimeError("unreachable LLM retry state")

    def _render_chat_prompt(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> str:
        return self.prompt_manager.render(
            "general_chat_prompt",
            user_input=user_input,
            source_text="",
            book_title=book_title or "未知书名",
            author=author or "未知作者",
            memory_context="\n".join(memory_log) if memory_log else "暂无已归档成长卡片",
            conversation_context="\n".join(conversation_log[-12:]) if conversation_log else "暂无会话上下文",
        )

    @staticmethod
    def _chunk_to_text(chunk: Any) -> str:
        content = getattr(chunk, "content", chunk)
        if content is None:
            return ""
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    parts.append(str(item.get("text", "")))
                else:
                    parts.append(str(item))
            return "".join(parts)
        return str(content)

    def chat(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> str:
        logger.info(
            "开始普通对话：输入长度：%d 记忆数量：%d 历史轮数：%d",
            len(user_input),
            len(memory_log),
            len(conversation_log),
        )
        prompt = self._render_chat_prompt(
            user_input=user_input,
            book_title=book_title,
            author=author,
            memory_log=memory_log,
            conversation_log=conversation_log,
        )

        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="普通对话",
                input_payload={
                    "user_input": user_input,
                    "book_title": book_title,
                    "author": author,
                    "memory_log": memory_log,
                    "conversation_log": conversation_log[-12:],
                    "prompt": prompt,
                },
            )

        try:
            raw = self._invoke_with_connection_retry(
                lambda: self.model.invoke(prompt),
                operation="普通对话",
            )
            answer = str(getattr(raw, "content", raw)).strip()
            logger.info("普通对话完成：回复长度：%d", len(answer))
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, output_payload={"response": answer})
            return answer
        except Exception as exc:
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, error=str(exc))
            raise

    def evaluate_turn_memory(
        self,
        *,
        user_input: str,
        assistant_response: str,
        segment_context: list[str],
        long_term_facts: list[str],
    ) -> TurnMemoryEvaluationResult:
        prompt = self.prompt_manager.render(
            "turn_memory_evaluator_prompt",
            user_input=user_input,
            assistant_response=assistant_response,
            segment_context="\n".join(segment_context[-8:]) if segment_context else "暂无当前阶段上下文",
            long_term_facts="\n".join(long_term_facts[:8]) if long_term_facts else "暂无长期事实背景",
        )
        raw = self._invoke_with_connection_retry(
            lambda: self.model.invoke(self._ensure_json_keyword(prompt)),
            operation="单轮记忆评估",
        )
        return self._parse_model(raw, TurnMemoryEvaluationResult)

    def summarize_phase_memory(self, *, turns: list[str]) -> PhaseMemorySummaryResult:
        prompt = self.prompt_manager.render(
            "phase_memory_summarizer_prompt",
            turns="\n".join(turns),
            source_turn_count=str(len(turns)),
        )
        raw = self._invoke_with_connection_retry(
            lambda: self.model.invoke(self._ensure_json_keyword(prompt)),
            operation="阶段记忆总结",
        )
        return self._parse_model(raw, PhaseMemorySummaryResult)

    def summarize_manual_archive(
        self,
        *,
        phase_memory_summaries: list[str],
        recent_turns: list[str],
        book_title: str | None,
        author: str | None,
    ) -> str:
        prompt = self.prompt_manager.render(
            "manual_archive_prompt",
            book_title=book_title or "未知书名",
            author=author or "未知作者",
            phase_memory_summaries="\n".join(phase_memory_summaries) if phase_memory_summaries else "暂无阶段记忆总结",
            recent_turns="\n".join(recent_turns) if recent_turns else "暂无尾部对话",
        )
        raw = self._invoke_with_connection_retry(
            lambda: self.model.invoke(prompt),
            operation="手动归档总结",
        )
        return str(getattr(raw, "content", raw)).strip()

    def chat_stream(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> Iterator[str]:
        logger.info(
            "开始流式普通对话：输入长度：%d 记忆数量：%d 历史轮数：%d",
            len(user_input),
            len(memory_log),
            len(conversation_log),
        )
        prompt = self._render_chat_prompt(
            user_input=user_input,
            book_title=book_title,
            author=author,
            memory_log=memory_log,
            conversation_log=conversation_log,
        )

        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="流式普通对话",
                input_payload={
                    "user_input": user_input,
                    "book_title": book_title,
                    "author": author,
                    "memory_log": memory_log,
                    "conversation_log": conversation_log[-12:],
                    "prompt": prompt,
                },
            )

        response_parts: list[str] = []
        try:
            stream = getattr(self.model, "stream", None)
            if not callable(stream):
                response = self.chat(
                    user_input=user_input,
                    book_title=book_title,
                    author=author,
                    memory_log=memory_log,
                    conversation_log=conversation_log,
                )
                response_parts.append(response)
                yield response
            else:
                for attempt in range(1, self.connection_retry_attempts + 1):
                    try:
                        for raw_chunk in stream(prompt):
                            text = self._chunk_to_text(raw_chunk)
                            if not text:
                                continue
                            response_parts.append(text)
                            yield text
                        break
                    except Exception as exc:
                        if (
                            response_parts
                            or attempt >= self.connection_retry_attempts
                            or not _is_transient_llm_error(exc)
                        ):
                            raise
                        logger.warning(
                            "流式模型连接失败且尚未输出内容，准备重试：尝试：%d/%d 错误：%s",
                            attempt + 1,
                            self.connection_retry_attempts,
                            exc,
                        )
                        if self.retry_delay_seconds > 0:
                            sleep(self.retry_delay_seconds)
        except Exception as exc:
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, error=str(exc))
            raise
        else:
            answer = "".join(response_parts).strip()
            logger.info("流式普通对话完成：回复长度：%d", len(answer))
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, output_payload={"response": answer})

    @staticmethod
    def _ensure_json_keyword(prompt: str) -> str:
        """Ensure provider `json_object` mode requirement is satisfied."""
        if "json" in prompt.lower():
            return prompt

        suffix = (
            "\n\nOutput requirement:\n"
            "Return only a valid json object.\n"
            "Do not wrap the json in markdown.\n"
        )
        return prompt + suffix

    @staticmethod
    def _parse_model(raw: Any, model_type: type[ModelT]) -> ModelT:
        if isinstance(raw, model_type):
            return raw
        if isinstance(raw, BaseModel):
            return model_type.model_validate(raw.model_dump(mode="json"))

        content = getattr(raw, "content", raw)
        if isinstance(content, str):
            return model_type.model_validate_json(content)
        return model_type.model_validate(content)

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        logger.info(
            "开始模型模式识别：输入长度：%d 原文长度：%d",
            len(user_input),
            len(source_text),
        )
        prompt = self.prompt_manager.render(
            "classify_mode_prompt",
            user_input=user_input,
            source_text=source_text,
            book_title="",
            author="",
            memory_context="",
        )
        prompt_for_model = self._ensure_json_keyword(prompt)

        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="模型模式识别",
                input_payload={
                    "user_input": user_input,
                    "source_text": source_text,
                    "prompt": prompt_for_model,
                },
            )

        try:
            classifier = self.model.with_structured_output(ClassificationResult)
            result = classifier.invoke(prompt_for_model)
            mode = (
                result.mode
                if isinstance(result, ClassificationResult)
                else ClassificationResult.model_validate(result).mode
            )
            logger.info("模型模式识别完成：模式：%s", mode.value)

            if collector is not None and trace_step_idx is not None:
                collector.end_step(
                    trace_step_idx,
                    output_payload={
                        "mode": mode.value,
                        "raw_result": (
                            result.model_dump(mode="json")
                            if isinstance(result, BaseModel)
                            else result
                        ),
                    },
                )
            return mode
        except Exception as exc:
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, error=str(exc))
            raise

    def analyze(
        self,
        *,
        mode: ReadingMode,
        user_input: str,
        source_text: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
    ) -> AnalysisObject:
        logger.info(
            "开始模型分析：模式：%s 输入长度：%d 原文长度：%d 记忆数量：%d",
            mode.value,
            len(user_input),
            len(source_text),
            len(memory_log),
        )
        memory_context = "\n".join(memory_log) if memory_log else "暂无历史记录"
        prompt = self.prompt_manager.render_for_mode(
            mode,
            user_input=user_input,
            source_text=source_text,
            book_title=book_title,
            author=author,
            memory_context=memory_context,
        )
        prompt_for_model = self._ensure_json_keyword(prompt)

        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name=f"模型分析（{mode.value}）",
                input_payload={
                    "mode": mode.value,
                    "user_input": user_input,
                    "source_text": source_text,
                    "book_title": book_title,
                    "author": author,
                    "memory_log": memory_log,
                    "prompt": prompt_for_model,
                },
            )

        try:
            raw = self.model.invoke(prompt_for_model)
            raw_content = getattr(raw, "content", raw)
            parsed = parse_analysis_object(raw_content, mode)
            logger.info(
                "模型分析完成：模式：%s 卡片标题：%s 核心观点数：%d",
                mode.value,
                parsed.card_title,
                len(parsed.core_points),
            )
            if collector is not None and trace_step_idx is not None:
                collector.end_step(
                    trace_step_idx,
                    output_payload={
                        "analysis_object": parsed.model_dump(mode="json"),
                        "raw_model_output": raw_content,
                    },
                )
            return parsed
        except Exception as exc:
            if collector is not None and trace_step_idx is not None:
                collector.end_step(trace_step_idx, error=str(exc))
            raise


@dataclass
class MockReadingCoachLLM:
    """Mock client for tests and offline runs."""

    prompt_manager: PromptManager = PromptManager()

    def chat(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> str:
        logger.info(
            "模拟普通对话：输入长度：%d 记忆数量：%d 历史轮数：%d",
            len(user_input),
            len(memory_log),
            len(conversation_log),
        )
        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="Mock 普通对话",
                input_payload={
                    "user_input": user_input,
                    "book_title": book_title,
                    "author": author,
                    "memory_log": memory_log,
                    "conversation_log": conversation_log[-12:],
                },
            )

        memory_hint = f"我会参考你当前工作记忆里的 {len(memory_log)} 个片段。" if memory_log else "目前还没有可用的工作记忆。"
        response = (
            f"我读到的是：{user_input.strip()}\n\n"
            f"{memory_hint}\n"
            "先不用急着归档，我们可以继续把这个想法聊透。"
        )
        if collector is not None and trace_step_idx is not None:
            collector.end_step(trace_step_idx, output_payload={"response": response})
        return response

    def chat_stream(
        self,
        *,
        user_input: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
        conversation_log: list[str],
    ) -> Iterator[str]:
        response = self.chat(
            user_input=user_input,
            book_title=book_title,
            author=author,
            memory_log=memory_log,
            conversation_log=conversation_log,
        )
        for line in response.splitlines(keepends=True):
            yield line

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        text = (user_input or source_text or "").strip()
        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="Mock 模式识别",
                input_payload={"user_input": user_input, "source_text": source_text},
            )

        if any(keyword in text for keyword in ("整本书", "复盘", "读后")):
            mode = ReadingMode.book_review
        elif any(keyword in text for keyword in ("之前", "刚才", "前面", "上次")):
            mode = ReadingMode.history_qa
        elif len(text) > 320:
            mode = ReadingMode.chapter_deep_read
        else:
            mode = ReadingMode.excerpt_reflection

        logger.info("模拟模式识别结果：模式：%s", mode.value)
        if collector is not None and trace_step_idx is not None:
            collector.end_step(trace_step_idx, output_payload={"mode": mode.value})
        return mode

    def analyze(
        self,
        *,
        mode: ReadingMode,
        user_input: str,
        source_text: str,
        book_title: str | None,
        author: str | None,
        memory_log: list[str],
    ) -> AnalysisObject:
        logger.info(
            "Mock 分析执行：模式：%s 原文长度：%d 记忆数量：%d",
            mode.value,
            len(source_text),
            len(memory_log),
        )
        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name=f"Mock 分析（{mode.value}）",
                input_payload={
                    "mode": mode.value,
                    "user_input": user_input,
                    "source_text": source_text,
                    "book_title": book_title,
                    "author": author,
                    "memory_log": memory_log,
                },
            )

        memory_hint = memory_log[-1] if memory_log else "暂无历史记录"
        base_summary = source_text.strip()[:120] if source_text.strip() else user_input.strip()[:120]
        if not base_summary:
            base_summary = "用户尚未提供有效文本"

        mode_label = mode.value.replace("_", " ")
        analysis = AnalysisObject(
            mode=mode,
            card_title=f"{book_title or '读书成长'} - {mode_label}",
            card_summary=f"围绕输入内容生成了 {mode.value} 分析。",
            summary=(
                f"已完成 {mode.value} 分析：{base_summary}"
                if mode is not ReadingMode.history_qa
                else f"基于历史记忆回答：{memory_hint}"
            ),
            reason="基于输入文本、会话记忆和模式规则进行归纳得到该结论。",
            core_points=[
                "提炼了文本中的一个核心主张",
                "建立了与个人实践的关联",
                "给出了可执行的下一步",
            ],
            key_concepts=[
                KeyConcept(term="核心观点", explanation="当前文本中最值得落地的洞察"),
                KeyConcept(term="自我联系", explanation="把观点映射到自己的处境"),
            ],
            key_quotes=[source_text[:80] if source_text else user_input[:80]],
            growth_themes=["主动反思", "行动闭环"],
            reflection_questions=[
                "这条观点与我当前最紧迫的问题有什么关系？",
                "如果只做一件小事，我会先做什么？",
            ],
            micro_action="今天结束前，把一个观点转化为 10 分钟可执行动作并完成。",
        )

        if collector is not None and trace_step_idx is not None:
            collector.end_step(
                trace_step_idx,
                output_payload={"analysis_object": analysis.model_dump(mode="json")},
            )
        return analysis

    def evaluate_turn_memory(
        self,
        *,
        user_input: str,
        assistant_response: str,
        segment_context: list[str],
        long_term_facts: list[str],
    ) -> TurnMemoryEvaluationResult:
        normalized = user_input.strip()
        preference_signal = any(keyword in normalized for keyword in ("希望", "以后", "请你", "偏好", "尽量"))
        action_signal = any(keyword in normalized for keyword in ("行动", "下一步", "反馈", "具体"))
        score = 88 if normalized else 20
        score = min(100, score + (4 if action_signal else 0))
        candidates = []
        if preference_signal:
            candidates.append(
                {
                    "fact_type": "preference",
                    "content": normalized or "用户偏好更具体的行动建议",
                    "confidence": 0.88,
                    "evidence": f"用户原话：{normalized or user_input}",
                }
            )
        return TurnMemoryEvaluationResult.model_validate(
            {
                "conversation_quality_score": score,
                "quality_reason": "Mock 根据用户输入长度和行动信号给出可复用评分。",
                "is_phase_memory_worthy": bool(normalized),
                "phase_memory_reason": "Mock 默认认为完整 turn 适合参与阶段总结。",
                "long_term_fact_signal": bool(candidates),
                "long_term_facts": candidates,
            }
        )

    def summarize_phase_memory(self, *, turns: list[str]) -> PhaseMemorySummaryResult:
        latest = turns[-1] if turns else "暂无对话"
        return PhaseMemorySummaryResult(
            summary=f"这 20 轮围绕同一主题逐步收敛，最新焦点是：{latest[:60]}",
            themes=["行动闭环", "阶段复盘"],
            open_questions=["下一轮最值得继续追问的阻碍是什么？"],
            next_actions=["把本阶段的一个结论转成可执行的小动作。"],
            source_turn_count=len(turns),
        )

    def summarize_manual_archive(
        self,
        *,
        phase_memory_summaries: list[str],
        recent_turns: list[str],
        book_title: str | None,
        author: str | None,
    ) -> str:
        parts = []
        if phase_memory_summaries:
            parts.append(f"阶段沉淀：{phase_memory_summaries[-1]}")
        if recent_turns:
            parts.append(f"当前收尾：{recent_turns[-1][:80]}")
        if not parts:
            parts.append("当前阶段暂无足够内容。")
        return "；".join(parts)


def create_llm_client() -> ReadingCoachLLM:
    """Build LLM client from env configuration.

    - `LLM_BACKEND=mock`: use MockReadingCoachLLM.
    - `LLM_BACKEND=registry`: read provider config from config.yaml and build real model.
    """

    backend = os.getenv("LLM_BACKEND", "registry").strip().lower()
    logger.info("创建模型客户端：后端：%s", backend)
    if backend == "mock":
        logger.info("使用模拟模型客户端")
        return MockReadingCoachLLM()

    provider_name = os.getenv("LLM_PROVIDER", "qwen").strip().lower() or "qwen"
    config_path = os.getenv("APP_CONFIG_PATH")
    provider_config = get_llm_provider_config(
        provider_name=provider_name,
        config_path=config_path,
    )

    logger.info(
        "使用注册模型：提供方：%s 模型：%s 地址：%s",
        provider_name,
        provider_config.get("model"),
        provider_config.get("base_url"),
    )
    llm_factory = LLMFactory.from_config(provider_config)
    llm_model = llm_factory.build()
    return RegistryReadingCoachLLM(llm=llm_model)



