from __future__ import annotations

from app.domain.enums import ReadingMode, VALID_READING_MODES
from app.graph.state import ReadingGraphState

_HISTORY_KEYWORDS = ("之前", "刚才", "前面", "我前面", "我之前", "上次", "还记得")
_BOOK_REVIEW_KEYWORDS = ("读完这本书", "整本书", "全书", "复盘", "读后总结", "整书")


def heuristic_classify_mode(text: str) -> ReadingMode | None:
    normalized = text.strip().lower()
    if not normalized:
        return None

    if any(keyword in normalized for keyword in _BOOK_REVIEW_KEYWORDS):
        return ReadingMode.book_review

    if any(keyword in normalized for keyword in _HISTORY_KEYWORDS):
        return ReadingMode.history_qa

    text_len = len(normalized)
    if text_len <= 160:
        return ReadingMode.excerpt_reflection
    if text_len >= 380:
        return ReadingMode.chapter_deep_read

    return None


def route_by_mode(state: ReadingGraphState) -> str:
    if state.get("error"):
        return "error"

    mode = state.get("mode")
    if not mode:
        return "error"

    if mode not in VALID_READING_MODES:
        return "error"

    return mode


def route_on_error(state: ReadingGraphState) -> str:
    return "error" if state.get("error") else "ok"
