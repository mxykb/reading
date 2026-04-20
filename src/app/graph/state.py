from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class ReadingGraphState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    user_input: str
    source_text: str
    mode: str
    book_title: str | None
    author: str | None
    analysis_object: dict[str, Any]
    session_memory_log: list[str]
    current_growth_card: dict[str, Any]
    final_response: str
    error: str | None
