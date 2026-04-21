from __future__ import annotations

from app.domain.enums import ReadingMode, VALID_READING_MODES
from app.graph.state import ReadingGraphState
from app.utils.logging import get_logger

logger = get_logger(__name__)

_HISTORY_KEYWORDS = ("之前", "刚才", "前面", "我前面", "我之前", "上次", "还记得")
_BOOK_REVIEW_KEYWORDS = ("读完这本书", "整本书", "全书", "复盘", "读后总结", "整书")


def heuristic_classify_mode(text: str) -> ReadingMode | None:
    normalized = text.strip().lower()
    if not normalized:
        logger.debug("routing.heuristic.empty")
        return None

    if any(keyword in normalized for keyword in _BOOK_REVIEW_KEYWORDS):
        logger.info("routing.heuristic.hit mode=%s", ReadingMode.book_review.value)
        return ReadingMode.book_review

    if any(keyword in normalized for keyword in _HISTORY_KEYWORDS):
        logger.info("routing.heuristic.hit mode=%s", ReadingMode.history_qa.value)
        return ReadingMode.history_qa

    text_len = len(normalized)
    if text_len <= 160:
        logger.info("routing.heuristic.hit mode=%s text_len=%d", ReadingMode.excerpt_reflection.value, text_len)
        return ReadingMode.excerpt_reflection
    if text_len >= 380:
        logger.info("routing.heuristic.hit mode=%s text_len=%d", ReadingMode.chapter_deep_read.value, text_len)
        return ReadingMode.chapter_deep_read

    logger.debug("routing.heuristic.miss text_len=%d", text_len)
    return None


def route_by_mode(state: ReadingGraphState) -> str:
    if state.get("error"):
        logger.warning("routing.by_mode.error error=%s", state.get("error"))
        return "error"

    mode = state.get("mode")
    if not mode:
        logger.warning("routing.by_mode.missing_mode")
        return "error"

    if mode not in VALID_READING_MODES:
        logger.warning("routing.by_mode.invalid_mode mode=%s", mode)
        return "error"

    logger.info("routing.by_mode.ok mode=%s", mode)
    return mode


def route_on_error(state: ReadingGraphState) -> str:
    has_error = bool(state.get("error"))
    if has_error:
        logger.warning("routing.on_error.hit error=%s", state.get("error"))
        return "error"
    return "ok"
