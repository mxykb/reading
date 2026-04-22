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
        logger.debug("模式识别启发式：输入为空")
        return None

    if any(keyword in normalized for keyword in _BOOK_REVIEW_KEYWORDS):
        logger.info("模式识别命中：%s", ReadingMode.book_review.value)
        return ReadingMode.book_review

    if any(keyword in normalized for keyword in _HISTORY_KEYWORDS):
        logger.info("模式识别命中：%s", ReadingMode.history_qa.value)
        return ReadingMode.history_qa

    text_len = len(normalized)
    if text_len <= 160:
        logger.info("模式识别命中：%s（长度：%d）", ReadingMode.excerpt_reflection.value, text_len)
        return ReadingMode.excerpt_reflection
    if text_len >= 380:
        logger.info("模式识别命中：%s（长度：%d）", ReadingMode.chapter_deep_read.value, text_len)
        return ReadingMode.chapter_deep_read

    logger.debug("模式识别未命中启发式（长度：%d）", text_len)
    return None


def route_by_mode(state: ReadingGraphState) -> str:
    if state.get("error"):
        logger.warning("路由到错误分支，错误：%s", state.get("error"))
        return "error"

    mode = state.get("mode")
    if not mode:
        logger.warning("路由失败：缺少模式")
        return "error"

    if mode not in VALID_READING_MODES:
        logger.warning("路由失败：无效 模式：%s", mode)
        return "error"

    logger.info("路由成功：模式：%s", mode)
    return mode


def route_on_error(state: ReadingGraphState) -> str:
    has_error = bool(state.get("error"))
    if has_error:
        logger.warning("检测到错误，转入错误处理：%s", state.get("error"))
        return "error"
    return "ok"

