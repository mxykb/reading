from __future__ import annotations

from enum import Enum


class ReadingMode(str, Enum):
    excerpt_reflection = "excerpt_reflection"
    chapter_deep_read = "chapter_deep_read"
    book_review = "book_review"
    history_qa = "history_qa"


VALID_READING_MODES: set[str] = {mode.value for mode in ReadingMode}
