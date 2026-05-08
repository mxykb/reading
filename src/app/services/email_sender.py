from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.utils.logging import get_logger

logger = get_logger(__name__)


class VerificationEmailSender(Protocol):
    def send_verification_code(
        self,
        *,
        email: str,
        code: str,
        expires_in_seconds: int,
    ) -> None:
        ...


@dataclass(frozen=True)
class SMTPEmailSender:
    host: str
    port: int
    username: str
    password: str
    from_email: str
    subject_template: str = "读书成长助手验证码"
    use_tls: bool = True
    use_ssl: bool = False
    timeout_seconds: int = 15

    def send_verification_code(
        self,
        *,
        email: str,
        code: str,
        expires_in_seconds: int,
    ) -> None:
        message = EmailMessage()
        message["From"] = self.from_email
        message["To"] = email
        message["Subject"] = self.subject_template
        message.set_content(
            "\n".join(
                [
                    "你好，",
                    "",
                    f"你的读书成长助手验证码是：{code}",
                    f"验证码将在 {expires_in_seconds // 60 or 1} 分钟后失效。",
                    "",
                    "如果这不是你的操作，请忽略这封邮件。",
                ]
            )
        )

        if self.use_ssl:
            with smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout_seconds) as client:
                if self.username:
                    client.login(self.username, self.password)
                client.send_message(message)
            return

        with smtplib.SMTP(self.host, self.port, timeout=self.timeout_seconds) as client:
            if self.use_tls:
                client.starttls()
            if self.username:
                client.login(self.username, self.password)
            client.send_message(message)


@dataclass(frozen=True)
class LoggingEmailSender:
    from_email: str = "no-reply@example.com"

    def send_verification_code(
        self,
        *,
        email: str,
        code: str,
        expires_in_seconds: int,
    ) -> None:
        logger.info(
            "邮件发送未配置真实 SMTP，已输出验证码日志：收件人：%s 发件人：%s 验证码：%s 有效期：%ss",
            email,
            self.from_email,
            code,
            expires_in_seconds,
        )


def build_verification_email_sender(config: dict) -> VerificationEmailSender:
    email_config = config.get("email", {})
    backend = str(email_config.get("backend") or "log").lower()
    from_email = str(email_config.get("from_email") or "no-reply@example.com")

    if backend != "smtp":
        return LoggingEmailSender(from_email=from_email)

    smtp_config = email_config.get("smtp", {})
    return SMTPEmailSender(
        host=str(smtp_config.get("host") or "127.0.0.1"),
        port=int(smtp_config.get("port") or 587),
        username=str(smtp_config.get("username") or ""),
        password=str(smtp_config.get("password") or ""),
        from_email=from_email,
        subject_template=str(email_config.get("verification_subject") or "读书成长助手验证码"),
        use_tls=bool(smtp_config.get("use_tls", True)),
        use_ssl=bool(smtp_config.get("use_ssl", False)),
        timeout_seconds=int(smtp_config.get("timeout_seconds") or 15),
    )
