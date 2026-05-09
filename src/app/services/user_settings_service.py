from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

from cryptography.fernet import Fernet, InvalidToken

from app.config_utils import list_llm_provider_configs
from app.llm.client import ReadingCoachLLM, RegistryReadingCoachLLM
from app.llm.factory import LLMFactory
from app.persistence.chat_repository import (
    ChatRepository,
    UserAuthAccountRecord,
    UserRecord,
    UserSettingsRecord,
)
from app.services.document_storage import DocumentStorage
from app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class LLMProviderOption:
    value: str
    label: str
    default_model: str | None
    default_base_url: str | None
    default_temperature: float | None
    default_max_tokens: int | None


class UserSettingsCipher:
    """Encrypt user-provided API keys before they are written into persistence."""

    def __init__(self, secret: str) -> None:
        if not secret:
            raise ValueError("settings secret must not be empty")
        digest = hashlib.sha256(secret.encode("utf-8")).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            raise ValueError("plaintext must not be empty")
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str | None) -> str | None:
        if not ciphertext:
            return None
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("stored api key cannot be decrypted with current secret") from exc


class DelegatingConfiguredLLM:
    """Reuse the current in-process mock/offline LLM while exposing the user-selected model name."""

    def __init__(self, *, base_llm: ReadingCoachLLM, model_name: str) -> None:
        self._base_llm = base_llm
        self.model_name = model_name
        self.model = type("ConfiguredModelRef", (), {"model_name": model_name})()

    def __getattr__(self, name: str):
        return getattr(self._base_llm, name)


class UserSettingsService:
    """Manage user-facing settings, provider defaults, and per-user LLM resolution."""

    def __init__(
        self,
        *,
        chat_repository: ChatRepository,
        project_config: dict[str, Any],
        settings_secret: str,
        document_storage: DocumentStorage | None = None,
    ) -> None:
        self.chat_repository = chat_repository
        self.project_config = project_config
        self.document_storage = document_storage
        self.cipher = UserSettingsCipher(settings_secret)
        raw_providers = list_llm_provider_configs(project_config)
        self.provider_defaults: dict[str, dict[str, Any]] = {}
        self.provider_options: list[LLMProviderOption] = []
        for provider in raw_providers:
            provider_name = str(provider.get("type") or provider.get("provider") or "").strip()
            if not provider_name:
                continue
            normalized = dict(provider)
            self.provider_defaults[provider_name] = normalized
            self.provider_options.append(
                LLMProviderOption(
                    value=provider_name,
                    label=str(provider.get("label") or provider_name),
                    default_model=self._optional_str(provider.get("model")),
                    default_base_url=self._optional_str(provider.get("base_url")),
                    default_temperature=self._optional_float(provider.get("temperature")),
                    default_max_tokens=self._optional_int(provider.get("max_tokens")),
                )
            )
        logger.info("初始化用户设置服务：可选模型提供商数量：%d", len(self.provider_options))

    def get_user_settings_record(self, *, user_id: str) -> UserSettingsRecord | None:
        return self.chat_repository.get_user_settings(user_id=user_id)

    def get_user_identity(self, *, user_id: str) -> tuple[UserRecord, UserAuthAccountRecord | None]:
        user = self.chat_repository.get_user_by_id(user_id)
        if user is None:
            raise ValueError("user not found")
        account = self.chat_repository.get_auth_account_by_user_id(user_id=user_id)
        return user, account

    def get_public_settings_payload(self, *, user_id: str) -> dict[str, Any]:
        user, account = self.get_user_identity(user_id=user_id)
        settings = self.chat_repository.get_user_settings(user_id=user_id)
        effective = self._build_effective_settings(settings=settings)
        return {
            "user": {
                "id": user.id,
                "email": account.email if account else user.username,
                "display_name": user.display_name,
                "avatar_url": self._normalize_avatar_url(user.avatar_url),
            },
            "model": {
                "provider": effective["llm_provider"],
                "model": effective["llm_model"],
                "base_url": effective["llm_base_url"],
                "temperature": effective["llm_temperature"],
                "max_tokens": effective["llm_max_tokens"],
                "has_api_key": bool(settings and settings.llm_api_key_encrypted),
            },
            "preferences": {
                "language_preference": effective["language_preference"],
                "theme_preference": effective["theme_preference"],
                "notifications_enabled": effective["notifications_enabled"],
                "daily_reminder_enabled": effective["daily_reminder_enabled"],
            },
            "privacy": {
                "storage_backend": str(self.project_config.get("storage", {}).get("backend") or "local"),
                "api_key_storage": "encrypted",
            },
            "provider_options": [
                {
                    "value": item.value,
                    "label": item.label,
                    "default_model": item.default_model,
                    "default_base_url": item.default_base_url,
                    "default_temperature": item.default_temperature,
                    "default_max_tokens": item.default_max_tokens,
                }
                for item in self.provider_options
            ],
        }

    def get_user_card_payload(self, *, user_id: str) -> dict[str, Any]:
        """Return the lightweight user summary used by the header avatar menu."""
        user, account = self.get_user_identity(user_id=user_id)
        return {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "email": account.email if account else None,
            "avatar_url": self._normalize_avatar_url(user.avatar_url),
        }

    def update_profile(
        self,
        *,
        user_id: str,
        display_name: str,
        avatar_url: str | None = None,
    ) -> UserRecord:
        clean_name = (display_name or "").strip()
        if not clean_name:
            raise ValueError("display name must not be empty")
        return self.chat_repository.update_user_profile(
            user_id=user_id,
            display_name=clean_name[:64],
            avatar_url=avatar_url,
        )

    def update_model_settings(
        self,
        *,
        user_id: str,
        provider: str,
        model: str,
        base_url: str | None,
        api_key: str | None,
        temperature: float | None,
        max_tokens: int | None,
    ) -> UserSettingsRecord:
        provider_name = (provider or "").strip()
        if provider_name not in self.provider_defaults:
            raise ValueError("unsupported llm provider")
        clean_model = (model or "").strip()
        if not clean_model:
            raise ValueError("model must not be empty")

        existing = self.chat_repository.get_user_settings(user_id=user_id)
        stored_api_key = existing.llm_api_key_encrypted if existing else None
        if api_key is not None and api_key.strip():
            stored_api_key = self.cipher.encrypt(api_key.strip())

        effective = self._build_effective_settings(settings=existing)
        return self.chat_repository.upsert_user_settings(
            user_id=user_id,
            llm_provider=provider_name,
            llm_model=clean_model,
            llm_base_url=self._optional_str(base_url) or self._optional_str(
                self.provider_defaults[provider_name].get("base_url")
            ),
            llm_api_key_encrypted=stored_api_key,
            llm_temperature=temperature if temperature is not None else effective["llm_temperature"],
            llm_max_tokens=max_tokens if max_tokens is not None else effective["llm_max_tokens"],
            language_preference=effective["language_preference"],
            theme_preference=effective["theme_preference"],
            notifications_enabled=effective["notifications_enabled"],
            daily_reminder_enabled=effective["daily_reminder_enabled"],
        )

    def update_preferences(
        self,
        *,
        user_id: str,
        language_preference: str,
        theme_preference: str,
        notifications_enabled: bool,
        daily_reminder_enabled: bool,
    ) -> UserSettingsRecord:
        clean_language = (language_preference or "").strip() or "zh-CN"
        clean_theme = (theme_preference or "").strip() or "system"
        if clean_theme not in {"system", "light", "dark"}:
            raise ValueError("theme_preference must be one of system/light/dark")

        existing = self.chat_repository.get_user_settings(user_id=user_id)
        effective = self._build_effective_settings(settings=existing)
        return self.chat_repository.upsert_user_settings(
            user_id=user_id,
            llm_provider=effective["llm_provider"],
            llm_model=effective["llm_model"],
            llm_base_url=effective["llm_base_url"],
            llm_api_key_encrypted=existing.llm_api_key_encrypted if existing else None,
            llm_temperature=effective["llm_temperature"],
            llm_max_tokens=effective["llm_max_tokens"],
            language_preference=clean_language,
            theme_preference=clean_theme,
            notifications_enabled=bool(notifications_enabled),
            daily_reminder_enabled=bool(daily_reminder_enabled),
        )

    def resolve_llm_for_user(
        self,
        *,
        user_id: str,
        fallback_llm: ReadingCoachLLM,
    ) -> ReadingCoachLLM:
        settings = self.chat_repository.get_user_settings(user_id=user_id)
        if settings is None or not settings.llm_provider or not settings.llm_model:
            return fallback_llm
        api_key = self.cipher.decrypt(settings.llm_api_key_encrypted)
        if not api_key:
            return fallback_llm

        provider_name = settings.llm_provider
        if provider_name not in self.provider_defaults:
            return fallback_llm

        if type(fallback_llm).__name__ == "MockReadingCoachLLM":
            return DelegatingConfiguredLLM(base_llm=fallback_llm, model_name=settings.llm_model)

        factory_builder = LLMFactory.by_name(provider_name)
        factory = factory_builder(
            model=settings.llm_model,
            api_key=api_key,
            base_url=settings.llm_base_url or self.provider_defaults[provider_name].get("base_url"),
            temperature=(
                settings.llm_temperature
                if settings.llm_temperature is not None
                else self.provider_defaults[provider_name].get("temperature", 0.2)
            ),
            max_tokens=(
                settings.llm_max_tokens
                if settings.llm_max_tokens is not None
                else self.provider_defaults[provider_name].get("max_tokens")
            ),
            timeout=self.provider_defaults[provider_name].get("timeout"),
        )
        # Build the selected provider/model on each request so the next turn
        # immediately reflects any settings the user just saved.
        return RegistryReadingCoachLLM(llm=factory.build())

    def export_payload(
        self,
        *,
        user_id: str,
        threads: list[dict[str, Any]],
        archives: list[dict[str, Any]],
    ) -> dict[str, Any]:
        payload = self.get_public_settings_payload(user_id=user_id)
        return {
            "user": payload["user"],
            "settings": {
                "model": payload["model"],
                "preferences": payload["preferences"],
                "privacy": payload["privacy"],
            },
            "threads": threads,
            "archives": archives,
        }

    def deactivate_user(self, *, user_id: str) -> bool:
        return self.chat_repository.deactivate_user(user_id=user_id)

    def _build_effective_settings(self, *, settings: UserSettingsRecord | None) -> dict[str, Any]:
        default_provider = self.provider_options[0].value if self.provider_options else None
        default_config = self.provider_defaults.get(default_provider or "", {})
        return {
            "llm_provider": settings.llm_provider if settings and settings.llm_provider else default_provider,
            "llm_model": settings.llm_model if settings and settings.llm_model else self._optional_str(
                default_config.get("model")
            ),
            "llm_base_url": settings.llm_base_url if settings and settings.llm_base_url else self._optional_str(
                default_config.get("base_url")
            ),
            "llm_temperature": (
                settings.llm_temperature
                if settings and settings.llm_temperature is not None
                else self._optional_float(default_config.get("temperature")) or 0.2
            ),
            "llm_max_tokens": (
                settings.llm_max_tokens
                if settings and settings.llm_max_tokens is not None
                else self._optional_int(default_config.get("max_tokens"))
            ),
            "language_preference": settings.language_preference if settings else "zh-CN",
            "theme_preference": settings.theme_preference if settings else "system",
            "notifications_enabled": settings.notifications_enabled if settings else True,
            "daily_reminder_enabled": settings.daily_reminder_enabled if settings else False,
        }

    def _normalize_avatar_url(self, avatar_url: str | None) -> str | None:
        if not avatar_url:
            return None
        if avatar_url.startswith("/storage/object/") or self.document_storage is None:
            return avatar_url

        minio_config = getattr(self.document_storage, "minio_config", {}) or {}
        public_base_url = str(minio_config.get("public_base_url") or "").rstrip("/")
        bucket = str(minio_config.get("bucket") or "").strip().strip("/")
        if not public_base_url or not bucket:
            return avatar_url

        legacy_prefix = f"{public_base_url}/{bucket}/"
        if not avatar_url.startswith(legacy_prefix):
            return avatar_url

        object_name = unquote(avatar_url[len(legacy_prefix) :]).strip().lstrip("/")
        if not object_name:
            return avatar_url

        try:
            # 旧版本把私有 MinIO 直链直接存到了库里，这里读时改写成
            # 需要登录态的应用内代理地址，避免老头像在浏览器里继续 403。
            return self.document_storage.build_access_url(object_name)
        except FileNotFoundError:
            return avatar_url

    @staticmethod
    def _optional_str(value: Any) -> str | None:
        text = str(value).strip() if value is not None else ""
        return text or None

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    @staticmethod
    def _optional_float(value: Any) -> float | None:
        if value is None or value == "":
            return None
        return float(value)
