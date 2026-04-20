from __future__ import annotations

from typing import Any

from app.registry import Registrable


class LLMFactory(Registrable):
    """统一的 LLM 工厂抽象。

    所有 provider 工厂都通过 registry 注册在该基类下，
    并对外暴露一致的 `build()` 方法。
    """

    def build(self) -> Any:
        raise NotImplementedError


class OpenAICompatibleFactory(LLMFactory):
    """兼容 OpenAI 协议的通用工厂实现。"""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        # 这些字段是实例化具体 ChatModel 所需的最小连接与推理参数。
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def build(self) -> Any:
        # 延迟导入，避免在不使用真实模型时引入额外启动开销。
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=self.model,
            base_url=self.base_url,
            api_key=self.api_key,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=self.timeout,
        )


@LLMFactory.register("qwen")
class QwenFactory(OpenAICompatibleFactory):
    """Qwen provider 工厂，默认指向 DashScope 兼容端点。"""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str | None = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )


@LLMFactory.register("deepseek")
class DeepSeekFactory(OpenAICompatibleFactory):
    """DeepSeek provider 工厂。"""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str | None = "https://api.deepseek.com",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )


@LLMFactory.register("crrc")
class CrrcFactory(OpenAICompatibleFactory):
    """CRRC provider 工厂（同样使用 OpenAI 兼容协议）。"""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str | None = "https://api.deepseek.com",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
