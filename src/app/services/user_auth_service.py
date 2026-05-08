from __future__ import annotations

from dataclasses import dataclass

from app.auth import hash_password, verify_password
from app.persistence.chat_repository import ChatRepository, UserAuthAccountRecord, UserRecord
from app.services.verification_codes import (
    VerificationCodeIssue,
    VerificationCodeService,
    normalize_email,
)


@dataclass
class UserAuthService:
    """Manage email verification, registration, and password login."""

    chat_repository: ChatRepository
    verification_codes: VerificationCodeService

    def issue_registration_code(self, *, email: str, client_ip: str) -> VerificationCodeIssue:
        normalized = normalize_email(email)
        if self.chat_repository.get_auth_account_by_email(email=normalized):
            raise ValueError("该邮箱已经注册")
        return self.verification_codes.issue_code(email=normalized, client_ip=client_ip)

    def register_user(
        self,
        *,
        email: str,
        code: str,
        password: str,
        confirm_password: str,
    ) -> UserRecord:
        normalized = normalize_email(email)
        if password != confirm_password:
            raise ValueError("两次输入的密码不一致")
        if len(password or "") < 8:
            raise ValueError("密码至少需要 8 位")
        if self.chat_repository.get_auth_account_by_email(email=normalized):
            raise ValueError("该邮箱已经注册")

        self.verification_codes.verify_code(email=normalized, code=code)
        display_name = self._build_display_name(normalized)
        return self.chat_repository.create_user_account(
            email=normalized,
            password_hash=hash_password(password),
            display_name=display_name,
        )

    def authenticate_user(self, *, email: str, password: str) -> UserRecord | None:
        normalized = normalize_email(email)
        account = self.chat_repository.get_auth_account_by_email(email=normalized)
        if account is None:
            return None
        if not verify_password(password, account.password_hash):
            return None
        return self.chat_repository.get_user_by_id(account.user_id)

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        return self.chat_repository.get_user_by_id(user_id)

    def get_auth_account_by_email(self, email: str) -> UserAuthAccountRecord | None:
        normalized = normalize_email(email)
        return self.chat_repository.get_auth_account_by_email(email=normalized)

    @staticmethod
    def _build_display_name(email: str) -> str:
        local_part = email.split("@", 1)[0].strip()
        return local_part[:32] or "读者"
