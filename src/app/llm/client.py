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

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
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
        result = classifier.invoke(prompt)
        # 3) 兼容模型返回对象或 dict 两种形式。
        if isinstance(result, ClassificationResult):
            return result.mode
        return ClassificationResult.model_validate(result).mode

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
        analyzer = self.model.with_structured_output(AnalysisObject)
        result = analyzer.invoke(prompt)
        return parse_analysis_object(result, mode)


@dataclass
class MockReadingCoachLLM:
    """测试与离线场景使用的 mock 客户端。"""

    prompt_manager: PromptManager = PromptManager()

    def classify_mode(self, *, user_input: str, source_text: str) -> ReadingMode:
        # 用启发式规则模拟分类，保证测试稳定且无需外部模型。
        text = (user_input or source_text or "").strip()
        if any(keyword in text for keyword in ("整本书", "复盘", "读后")):
            return ReadingMode.book_review
        if any(keyword in text for keyword in ("之前", "刚才", "前面", "上次")):
            return ReadingMode.history_qa
        if len(text) > 320:
            return ReadingMode.chapter_deep_read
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
    if backend == "mock":
        return MockReadingCoachLLM()

    # 默认 provider 为 qwen，可通过 LLM_PROVIDER 覆盖。
    provider_name = os.getenv("LLM_PROVIDER", "qwen").strip().lower() or "qwen"
    config_path = os.getenv("APP_CONFIG_PATH")
    provider_config = get_llm_provider_config(
        provider_name=provider_name,
        config_path=config_path,
    )

    # registry 负责根据 `type` 选择具体工厂并实例化真实模型对象。
    llm_factory = LLMFactory.from_config(provider_config)
    llm_model = llm_factory.build()
    return RegistryReadingCoachLLM(llm=llm_model)
