from __future__ import annotations

from app.persistence.chat_repository import MySQLChatRepository


class _FakeCursor:
    def __init__(self) -> None:
        self.executed: list[tuple[str, tuple | None]] = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def execute(self, sql: str, params=None) -> None:
        self.executed.append((sql, params))


class _FakeConnection:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def cursor(self) -> _FakeCursor:
        return self._cursor


def test_mysql_repository_can_create_user_account_without_unbound_local_error() -> None:
    repo = MySQLChatRepository(
        {
            "mysql": {
                "host": "127.0.0.1",
                "port": 3306,
                "username": "root",
                "password": "secret",
                "database": "reading_growth",
            }
        }
    )
    fake_cursor = _FakeCursor()
    fake_conn = _FakeConnection(fake_cursor)

    repo._initialize = lambda: None
    repo.get_auth_account_by_email = lambda *, email: None
    repo._connect = lambda *, database=None: fake_conn

    user = repo.create_user_account(
        email="reader@example.com",
        password_hash="hashed-password",
        display_name="Reader",
    )

    assert user.username == "reader@example.com"
    assert user.display_name == "Reader"
    assert user.avatar_url is None
    assert len(fake_cursor.executed) == 2
    assert "INSERT INTO users" in fake_cursor.executed[0][0]
    assert "INSERT INTO user_auth_accounts" in fake_cursor.executed[1][0]
