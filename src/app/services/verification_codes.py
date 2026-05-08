from __future__ import annotations

import re
from dataclasses import dataclass
from secrets import randbelow
from threading import RLock
from time import time


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class VerificationCodeError(ValueError):
    """Raised when a verification code is invalid or expired."""


class VerificationRateLimitError(ValueError):
    """Raised when the caller exceeds resend or IP limits."""


@dataclass(frozen=True)
class VerificationCodeIssue:
    code: str
    expires_in_seconds: int


@dataclass
class VerificationCodeEntry:
    code: str
    expires_at: float


def normalize_email(email: str) -> str:
    normalized = (email or "").strip().lower()
    if not EMAIL_PATTERN.match(normalized):
        raise ValueError("请输入有效的邮箱地址")
    return normalized


class VerificationCodeService:
    """Keep short-lived email verification codes in an in-process cache."""

    def __init__(
        self,
        *,
        ttl_seconds: int = 300,
        resend_cooldown_seconds: int = 60,
        ip_hourly_limit: int = 20,
    ) -> None:
        self.ttl_seconds = max(1, int(ttl_seconds))
        self.resend_cooldown_seconds = max(0, int(resend_cooldown_seconds))
        self.ip_hourly_limit = max(1, int(ip_hourly_limit))
        # 当前最小实现把验证码放在进程内缓存里，靠互斥锁保护并发访问。
        # 这样能满足单实例 MVP；如果后续扩成多实例，需要切到 Redis 之类的共享缓存。
        self._codes: dict[str, VerificationCodeEntry] = {}
        self._last_sent_at_by_email: dict[str, float] = {}
        self._send_history_by_ip: dict[str, list[float]] = {}
        self._lock = RLock()

    def issue_code(self, *, email: str, client_ip: str) -> VerificationCodeIssue:
        normalized = normalize_email(email)
        current_time = time()
        with self._lock:
            self._prune(current_time)
            self._check_email_cooldown(normalized, current_time)
            self._check_ip_hourly_limit(client_ip, current_time)

            code = f"{randbelow(1_000_000):06d}"
            self._codes[normalized] = VerificationCodeEntry(
                code=code,
                expires_at=current_time + self.ttl_seconds,
            )
            self._last_sent_at_by_email[normalized] = current_time
            self._send_history_by_ip.setdefault(client_ip, []).append(current_time)
            return VerificationCodeIssue(code=code, expires_in_seconds=self.ttl_seconds)

    def verify_code(self, *, email: str, code: str) -> None:
        normalized = normalize_email(email)
        candidate = (code or "").strip()
        current_time = time()
        with self._lock:
            self._prune(current_time)
            entry = self._codes.get(normalized)
            if entry is None:
                raise VerificationCodeError("验证码已过期或无效")
            if entry.code != candidate:
                raise VerificationCodeError("验证码错误")
            self._codes.pop(normalized, None)

    def _check_email_cooldown(self, email: str, current_time: float) -> None:
        last_sent_at = self._last_sent_at_by_email.get(email)
        if last_sent_at is None:
            return
        if current_time - last_sent_at < self.resend_cooldown_seconds:
            raise VerificationRateLimitError("同一个邮箱 60 秒内只能发送一次验证码")

    def _check_ip_hourly_limit(self, client_ip: str, current_time: float) -> None:
        recent = [
            sent_at
            for sent_at in self._send_history_by_ip.get(client_ip, [])
            if current_time - sent_at < 3600
        ]
        self._send_history_by_ip[client_ip] = recent
        if len(recent) >= self.ip_hourly_limit:
            raise VerificationRateLimitError("当前 IP 在 1 小时内发送验证码次数已达上限")

    def _prune(self, current_time: float) -> None:
        # 每次签发或校验前顺手清理过期状态，避免后台再起额外定时任务。
        expired_emails = [
            email
            for email, entry in self._codes.items()
            if entry.expires_at <= current_time
        ]
        for email in expired_emails:
            self._codes.pop(email, None)

        self._last_sent_at_by_email = {
            email: sent_at
            for email, sent_at in self._last_sent_at_by_email.items()
            if current_time - sent_at < self.resend_cooldown_seconds
        }
        self._send_history_by_ip = {
            client_ip: [sent_at for sent_at in history if current_time - sent_at < 3600]
            for client_ip, history in self._send_history_by_ip.items()
        }
