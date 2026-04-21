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

logger = get_logger(__name__)


class ClassificationResult(BaseModel):
    """模式分类的结构化输出。"""

    mode: ReadingMode


class ReadingCoachLLM(Protocol):
    """读书助手所需的最小 LLM 能力契约。"""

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
    """基于 registry 构建出的真实模型客户端封装。"""

    def __init__(
        self,
        *,
        llm: Any,
        prompt_manager: PromptManager | None = None,
    ) -> None:
        # prompt_manager 负责模板读取与渲染。
        self.prompt_manager = prompt_manager or PromptManager()
        # model 为具体的 LangChain ChatModel 实例（如 qwen/deepseek）。
        self.model = llm

        model_name = getattr(llm, "model_name", None) or getattr(llm, "model", None)
        logger.info(
            "llm.registry.init model_class=%s model_name=%s",
            type(llm).__name__,
            model_name,
        )

    @staticmethod
    def _ensure_json_keyword(prompt: str) -> str:
        """Ensure provider json_object mode requirement is satisfied.

        Some OpenAI-compatible providers require the input messages to contain
        the word `json` when response_format is json_object.
        """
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
        # 1) 渲染分类 Prompt。
        prompt = self.prompt_manager.render(
            "classify_mode_prompt",
            user_input=user_input,
            source_text=source_text,
            book_title="",
            author="",
            memory_context="",
        )
        # 2) 通过结构化输出约束模型返回字段。
        classifier = self.model.with_structured_output(ClassificationResult)
        prompt_for_model = self._ensure_json_keyword(prompt)
        result = classifier.invoke(prompt_for_model)
        # 3) 兼容模型返回对象或 dict 两种形式。
        mode = result.mode if isinstance(result, ClassificationResult) else ClassificationResult.model_validate(result).mode
        logger.info("llm.classify.done mode=%s", mode.value)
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
            "llm.analyze.start mode=%s user_len=%d source_len=%d memory_count=%d",
            mode.value,
            len(user_input),
            len(source_text),
            len(memory_log),
        )
        # 1) 拼接历史记忆作为上下文，让 history_qa 能引用会话沉淀。
        memory_context = "\n".join(memory_log) if memory_log else "暂无历史记录"
        # 2) 按模式渲染对应 Prompt 模板。
        prompt = self.prompt_manager.render_for_mode(
            mode,
            user_input=user_input,
            source_text=source_text,
            book_title=book_title,
            author=author,
            memory_context=memory_context,
        )
        # 3) 结构化输出后再统一校验，确保下游节点使用稳定 schema。
        prompt_for_model = self._ensure_json_keyword(prompt)
        raw = self.model.invoke(prompt_for_model)
        raw_content = getattr(raw, "content", raw)
        parsed = parse_analysis_object(raw_content, mode)
        logger.info(
            "llm.analyze.done mode=%s card_title=%s core_points=%d",
            mode.value,
            parsed.card_title,
            len(parsed.core_points),
        )
        return parsed


@dataclass
class MockReadingCoachLLM:
    """测试与离线场景使用的 mock 客户端。"""

    prompt_manager: PromptManager = PromptManager()

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        # 用启发式规则模拟分类，保证测试稳定且无需外部模型。
        text = (user_input or source_text or "").strip()
        if any(keyword in text for keyword in ("整本书", "复盘", "读后")):
            logger.info("llm.mock.classify mode=%s", ReadingMode.book_review.value)
            return ReadingMode.book_review
        if any(keyword in text for keyword in ("之前", "刚才", "前面", "上次")):
            logger.info("llm.mock.classify mode=%s", ReadingMode.history_qa.value)
            return ReadingMode.history_qa
        if len(text) > 320:
            logger.info("llm.mock.classify mode=%s", ReadingMode.chapter_deep_read.value)
            return ReadingMode.chapter_deep_read
        logger.info("llm.mock.classify mode=%s", ReadingMode.excerpt_reflection.value)
        return ReadingMode.excerpt_reflection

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
        # 构造一个固定结构的 AnalysisObject，便于流程与 API 测试断言。
        memory_hint = memory_log[-1] if memory_log else "暂无历史记录"
        base_summary = source_text.strip()[:120] if source_text.strip() else user_input.strip()[:120]
        if not base_summary:
            base_summary = "用户尚未提供有效文本"

        mode_label = mode.value.replace("_", " ")
        return AnalysisObject(
            mode=mode,
            card_title=f"{book_title or '读书成长'} - {mode_label}",
            card_summary=f"围绕输入内容生成了 {mode.value} 分析。",
            summary=(
                f"已完成 {mode.value} 分析：{base_summary}"
                if mode is not ReadingMode.history_qa
                else f"基于历史记忆回答：{memory_hint}"
            ),
            core_points=[
                "提炼了文本中的一个核心主张",
                "建立了与个人实践的关联",
                "给出了可执行的下一步",
            ],
            key_concepts=[
                KeyConcept(term="核心观点", explanation="当前文本中最值得落地的洞见"),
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


def create_llm_client() -> ReadingCoachLLM:
    """根据环境变量构建 LLM 客户端。

    - `LLM_BACKEND=mock`: 使用 MockReadingCoachLLM。
    - `LLM_BACKEND=registry`: 从 config.yaml 读取 provider 并通过 registry 构建。
    """

    backend = os.getenv("LLM_BACKEND", "registry").strip().lower()
    logger.info("llm.client.create backend=%s", backend)
    if backend == "mock":
        logger.info("llm.client.use_mock")
        return MockReadingCoachLLM()

    # 默认 provider 为 qwen，可通过 LLM_PROVIDER 覆盖。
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
    # registry 负责根据 `type` 选择具体工厂并实例化真实模型对象。
    llm_factory = LLMFactory.from_config(provider_config)
    llm_model = llm_factory.build()
    return RegistryReadingCoachLLM(llm=llm_model)
