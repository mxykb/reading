from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel

from app.config_utils import get_llm_provider_config
from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject, KeyConcept
from app.llm.factory import LLMFactory
from app.llm.parser import parse_analysis_object
from app.llm.prompts import PromptManager
from app.utils.logging import get_logger
from app.utils.tracing import get_active_trace_collector

logger = get_logger(__name__)


class ClassificationResult(BaseModel):
    """Structured output for mode classification."""

    mode: ReadingMode


class ReadingCoachLLM(Protocol):
    """Minimal LLM contract used by graph nodes."""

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


class RegistryReadingCoachLLM:
    """Real model client based on registry-provided ChatModel."""

    def __init__(
        self,
        *,
        llm: Any,
        prompt_manager: PromptManager | None = None,
    ) -> None:
        # Prompt manager handles loading and rendering prompt templates.
        self.prompt_manager = prompt_manager or PromptManager()
        # Concrete LangChain chat model, e.g. Qwen/DeepSeek OpenAI-compatible model.
        self.model = llm

        model_name = getattr(llm, "model_name", None) or getattr(llm, "model", None)
        logger.info(
            "llm.registry.init model_class=%s model_name=%s",
            type(llm).__name__,
            model_name,
        )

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

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        logger.info(
            "llm.classify.start user_len=%d source_len=%d",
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
                name="llm.classify_mode",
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
            logger.info("llm.classify.done mode=%s", mode.value)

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
            "llm.analyze.start mode=%s user_len=%d source_len=%d memory_count=%d",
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
                name=f"llm.analyze.{mode.value}",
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
                "llm.analyze.done mode=%s card_title=%s core_points=%d",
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

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        text = (user_input or source_text or "").strip()
        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name="llm.mock.classify_mode",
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

        logger.info("llm.mock.classify mode=%s", mode.value)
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
            "llm.mock.analyze mode=%s source_len=%d memory_count=%d",
            mode.value,
            len(source_text),
            len(memory_log),
        )
        collector = get_active_trace_collector()
        trace_step_idx: int | None = None
        if collector:
            trace_step_idx = collector.start_step(
                name=f"llm.mock.analyze.{mode.value}",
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


def create_llm_client() -> ReadingCoachLLM:
    """Build LLM client from env configuration.

    - `LLM_BACKEND=mock`: use MockReadingCoachLLM.
    - `LLM_BACKEND=registry`: read provider config from config.yaml and build real model.
    """

    backend = os.getenv("LLM_BACKEND", "registry").strip().lower()
    logger.info("llm.client.create backend=%s", backend)
    if backend == "mock":
        logger.info("llm.client.use_mock")
        return MockReadingCoachLLM()

    provider_name = os.getenv("LLM_PROVIDER", "qwen").strip().lower() or "qwen"
    config_path = os.getenv("APP_CONFIG_PATH")
    provider_config = get_llm_provider_config(
        provider_name=provider_name,
        config_path=config_path,
    )

    logger.info(
        "llm.client.use_registry provider=%s model=%s base_url=%s",
        provider_name,
        provider_config.get("model"),
        provider_config.get("base_url"),
    )
    llm_factory = LLMFactory.from_config(provider_config)
    llm_model = llm_factory.build()
    return RegistryReadingCoachLLM(llm=llm_model)

