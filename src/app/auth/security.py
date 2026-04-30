from __future__ import annotations

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthSettings:
    """Runtime auth settings for password-only login."""

    enabled: bool
    password_hash: str
    session_secret: str


@dataclass(frozen=True)
class AdminAuthSettings:
    """Runtime auth settings for hidden admin access."""

    enabled: bool
    password_hash: str
    session_key: str = "admin_authenticated"


def hash_password(password: str, *, iterations: int = 390000, salt: bytes | None = None) -> str:
    """Hash password using PBKDF2-HMAC-SHA256.

    Stored format: pbkdf2_sha256$<iterations>$<salt_b64>$<digest_b64>
    """

    if not password:
        raise ValueError("password must not be empty")

    raw_salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), raw_salt, iterations)
    salt_b64 = base64.urlsafe_b64encode(raw_salt).decode("ascii")
    digest_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${iterations}${salt_b64}${digest_b64}"


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify password against encoded PBKDF2 hash string."""

    if not password or not encoded_hash:
        return False

    try:
        algorithm, iterations_text, salt_b64, digest_b64 = encoded_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        raw_salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        expected_digest = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
    except Exception:
        return False

    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        raw_salt,
        iterations,
    )
    return hmac.compare_digest(actual_digest, expected_digest)


def build_auth_settings(
    auth_config: dict,
    *,
    enabled_override: bool | None = None,
    password_hash_override: str | None = None,
    session_secret_override: str | None = None,
) -> AuthSettings:
    """Build AuthSettings from config and optional overrides."""

    enabled = bool(auth_config.get("enabled", False)) if enabled_override is None else enabled_override
    password_hash = (
        auth_config.get("password_hash", "") if password_hash_override is None else password_hash_override
    )
    session_secret = (
        auth_config.get("session_secret", "dev-session-secret")
        if session_secret_override is None
        else session_secret_override
    )

    if enabled and not password_hash:
        raise ValueError("auth is enabled but auth.password_hash is empty")

    return AuthSettings(
        enabled=enabled,
        password_hash=password_hash,
        session_secret=session_secret,
    )


def build_admin_auth_settings(
    admin_config: dict,
    *,
    password_hash_override: str | None = None,
) -> AdminAuthSettings:
    """Build hidden admin auth settings from config and optional overrides."""

    password_hash = (
        admin_config.get("password_hash", "")
        if password_hash_override is None
        else password_hash_override
    )
    enabled = bool(admin_config.get("enabled", bool(password_hash)))
    session_key = str(admin_config.get("session_key", "admin_authenticated"))

    if enabled and not password_hash:
        raise ValueError("admin auth is enabled but admin.password_hash is empty")

    return AdminAuthSettings(
        enabled=enabled,
        password_hash=password_hash,
        session_key=session_key,
    )
