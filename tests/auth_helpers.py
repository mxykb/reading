from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient


@dataclass
class SentVerificationEmail:
    email: str
    code: str
    expires_in_seconds: int


class CaptureEmailSender:
    """Collect verification emails in memory so tests can complete the flow."""

    def __init__(self) -> None:
        self.messages: list[SentVerificationEmail] = []

    def send_verification_code(
        self,
        *,
        email: str,
        code: str,
        expires_in_seconds: int,
    ) -> None:
        self.messages.append(
            SentVerificationEmail(
                email=email,
                code=code,
                expires_in_seconds=expires_in_seconds,
            )
        )

    def last_code_for(self, email: str) -> str:
        normalized = email.strip().lower()
        for message in reversed(self.messages):
            if message.email == normalized:
                return message.code
        raise AssertionError(f"verification code for {normalized} not found")


def register_user_via_api(
    client: TestClient,
    sender: CaptureEmailSender,
    *,
    email: str = "reader@example.com",
    password: str = "ReaderPass_2026!",
    confirm_password: str | None = None,
) -> None:
    response = client.post("/auth/register/send-code", json={"email": email})
    assert response.status_code == 200, response.text

    code = sender.last_code_for(email)
    register = client.post(
        "/auth/register",
        json={
            "email": email,
            "code": code,
            "password": password,
            "confirm_password": confirm_password or password,
        },
    )
    assert register.status_code == 200, register.text


def login_user_via_api(
    client: TestClient,
    *,
    email: str = "reader@example.com",
    password: str = "ReaderPass_2026!",
) -> None:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
