from __future__ import annotations

from pathlib import Path

from app.llm.client import MockReadingCoachLLM
from app.services.reading_service import ReadingService
from app.services.trace_storage import TraceStorage
from app.utils.tracing import SessionTraceWriter


def test_chat_trace_is_persisted_as_partitioned_markdown_object(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRACE_ENABLED", "true")
    trace_storage = TraceStorage(
        {
            "storage": {
                "backend": "local",
                "local_dir": str(tmp_path),
                "minio": {"object_prefix": "reading-growth"},
            }
        }
    )

    service = ReadingService(
        llm=MockReadingCoachLLM(),
        trace_writer=SessionTraceWriter(trace_storage=trace_storage),
    )
    message = "neutral reading reflection context without mode keywords. " * 2

    result = service.chat(
        thread_id="trace-thread-1",
        message=message,
        book_title="Test Book",
        author="Test Author",
        mode=None,
        request_id="req-trace-1",
    )

    assert result.analysis_object is None

    trace_root = tmp_path / "reading-growth" / "traces" / "trace-thread-1"
    trace_files = list(trace_root.rglob("*.md"))
    assert len(trace_files) == 1
    assert not (tmp_path / "trace-thread-1.md").exists()

    content = trace_files[0].read_text(encoding="utf-8")
    assert "会话ID: trace-thread-1" in content
    assert "请求ID: req-trace-1" in content
    assert "用户输入:" in content
    assert "Mock 普通对话" in content
    assert "最终结果:" in content
    assert "response:" in content
