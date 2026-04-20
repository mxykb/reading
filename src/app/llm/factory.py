from __future__ import annotations

from typing import Any

from app.registry import Registrable


class LLMFactory(Registrable):
    def build(self) -> Any:
        raise NotImplementedError


class OpenAICompatibleFactory(LLMFactory):
    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def build(self) -> Any:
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
