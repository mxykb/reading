from __future__ import annotations

import os
from pathlib import Path
from typing import Any, TypeVar

import yaml

from app.registry import Registrable
from app.utils.logging import get_logger

logger = get_logger(__name__)

RegistrableType = TypeVar("RegistrableType", bound=Registrable)


def get_project_root() -> Path:
    return Path(__file__).resolve().parent


def get_project_config_path(config_path: str | Path | None = None) -> Path:
    candidate = config_path or os.getenv("APP_CONFIG_PATH")
    if candidate:
        return Path(candidate).expanduser().resolve()
    return get_project_root() / "config.yaml"


def load_project_config(config_path: str | Path | None = None) -> dict[str, Any]:
    path = get_project_config_path(config_path)
    if not path.exists():
        logger.error("读取配置失败，文件不存在：%s", path)
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}
    logger.info("读取配置成功：%s，包含键：%s", path, sorted(config.keys()))
    return config


def list_llm_provider_configs(
    config: dict[str, Any] | None = None,
    config_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    project_config = config or load_project_config(config_path)
    llm_section = project_config.get("llm", {})
    providers = llm_section.get("provider", [])

    if isinstance(providers, dict):
        providers = [providers]
    elif not isinstance(providers, list):
        if "type" in llm_section or "provider" in llm_section:
            providers = [llm_section]
        else:
            providers = []

    normalized: list[dict[str, Any]] = []
    for provider in providers:
        provider_copy = dict(provider)
        provider_type = provider_copy.get("type") or provider_copy.get("provider")
        if provider_type:
            provider_copy.setdefault("type", provider_type)
        normalized.append(provider_copy)

    logger.info("可用模型提供方数量：%d", len(normalized))
    return normalized


def get_llm_provider_config(
    provider_name: str | None = None,
    config: dict[str, Any] | None = None,
    config_path: str | Path | None = None,
) -> dict[str, Any]:
    providers = list_llm_provider_configs(config=config, config_path=config_path)
    if not providers:
        path = get_project_config_path(config_path)
        logger.error("未找到模型提供方配置：%s", path)
        raise RuntimeError(f"No llm.provider configuration found in {path}")

    if provider_name is None:
        selected = providers[0]
        logger.info("使用默认模型提供方：%s", selected.get("type") or selected.get("provider"))
        return selected

    for provider in providers:
        provider_type = provider.get("type") or provider.get("provider")
        if provider_type == provider_name:
            logger.info("已选择模型提供方：%s", provider_name)
            return provider

    available = [item.get("type") or item.get("provider") for item in providers]
    logger.error("模型提供方不存在：%s，可选项：%s", provider_name, available)
    raise ValueError(
        f"Provider '{provider_name}' not found in config.yaml. Available providers: {available}"
    )


def build_registrable_config(
    register_type: str,
    provider_name: str | None = None,
    config: dict[str, Any] | None = None,
    config_path: str | Path | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    component_config = {
        "type": register_type,
        "llm": get_llm_provider_config(
            provider_name=provider_name,
            config=config,
            config_path=config_path,
        ),
    }
    component_config.update(kwargs)
    logger.info("构建注册配置，类型：%s", register_type)
    return component_config


def build_from_project_config(
    base_cls: type[RegistrableType],
    register_type: str,
    provider_name: str | None = None,
    config: dict[str, Any] | None = None,
    config_path: str | Path | None = None,
    **kwargs: Any,
) -> RegistrableType:
    component_config = build_registrable_config(
        register_type=register_type,
        provider_name=provider_name,
        config=config,
        config_path=config_path,
        **kwargs,
    )
    logger.info("根据项目配置实例化：%s，类型：%s", base_cls.__name__, register_type)
    return base_cls.from_config(component_config)
