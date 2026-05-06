from __future__ import annotations

from typing import TypedDict


class ChatPipelineState(TypedDict, total=False):
    user_id: str
    thread_id: str
    segment_id: str
    user_input: str
    book_title: str | None
    author: str | None
    assistant_response: str
    working_memory_sections: list[dict[str, str]]
    working_memory_log: list[str]
    conversation_log: list[str]
    manual_archive_requested: bool
    persisted_user_message_id: str
    persisted_assistant_message_id: str
