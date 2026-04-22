from __future__ import annotations

from pathlib import Path

from app.llm.client import MockReadingCoachLLM
from app.services.reading_service import ReadingService


def test_chat_trace_is_persisted_per_thread_as_markdown(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRACE_ENABLED", "true")
    monkeypatch.setenv("TRACE_OUTPUT_DIR", str(tmp_path))

    service = ReadingService(llm=MockReadingCoachLLM())
    message = "neutral reading reflection context without mode keywords. " * 2

    result = service.chat(
        thread_id="trace-thread-1",
        message=message,
        book_title="Test Book",
        author="Test Author",
        mode=None,
        request_id="req-trace-1",
    )

    assert result.analysis_object is not None

    trace_file = tmp_path / "trace-thread-1.md"
    assert trace_file.exists()

    content = trace_file.read_text(encoding="utf-8")
    assert "Session Trace: trace-thread-1" in content
    assert "Chat Call" in content
    assert "### User Input" in content
    assert "llm.mock.classify_mode" in content
    assert "llm.mock.analyze" in content
    assert "### Final Result" in content
    assert "reason:" in content
