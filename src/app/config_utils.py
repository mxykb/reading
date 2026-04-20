from __future__ import annotations

from pathlib import Path
from typing import Any, TypeVar

import yaml

from app.registry import Registrable


RegistrableType = TypeVar("RegistrableType", bound=Registrable)


def get_project_root() -> Path:
    return Path(__file__).resolve().parent


def get_project_config_path(config_path: str | Path | None = None) -> Path:
    if config_path is None:
        return get_project_root() / "config.yaml"
    return Path(config_path).expanduser().resolve()


def load_project_config(config_path: str | Path | None = None) -> dict[str, Any]:
    path = get_project_config_path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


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

    return normalized


def get_llm_provider_config(
    provider_name: str | None = None,
    config: dict[str, Any] | None = None,
    config_path: str | Path | None = None,
) -> dict[str, Any]:
    providers = list_llm_provider_configs(config=config, config_path=config_path)
    if not providers:
        raise RuntimeError(
            f"No llm.provider configuration found in {get_project_config_path(config_path)}"
        )

    if provider_name is None:
        return providers[0]

    for provider in providers:
        provider_type = provider.get("type") or provider.get("provider")
        if provider_type == provider_name:
            return provider

    available = [item.get("type") or item.get("provider") for item in providers]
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
    return base_cls.from_config(component_config)
