from app.domain.enums import ReadingMode
from app.graph.routing import heuristic_classify_mode, route_by_mode


def test_heuristic_classify_book_review() -> None:
    text = "我读完这本书后，想做一次整本书复盘。"
    assert heuristic_classify_mode(text) == ReadingMode.book_review


def test_heuristic_classify_history_qa() -> None:
    text = "结合我之前读过的内容，帮我总结下一步。"
    assert heuristic_classify_mode(text) == ReadingMode.history_qa


def test_heuristic_classify_excerpt_for_short_text() -> None:
    text = "自律带来自由。"
    assert heuristic_classify_mode(text) == ReadingMode.excerpt_reflection


def test_route_by_mode_error_when_invalid() -> None:
    assert route_by_mode({"mode": "invalid"}) == "error"


def test_route_by_mode_success() -> None:
    assert route_by_mode({"mode": "chapter_deep_read"}) == "chapter_deep_read"
