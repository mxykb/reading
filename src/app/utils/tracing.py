from __future__ import annotations

import os
import re
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import yaml

from app.utils.logging import get_logger
from app.utils.time import utc_now

logger = get_logger(__name__)


def _as_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _safe_thread_id(thread_id: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9._-]+", "_", thread_id.strip())
    normalized = normalized.strip("._-")
    if not normalized:
        return "default-thread"
    return normalized[:80]


def _normalize_for_dump(value: Any) -> Any:
    """Convert complex Python values to YAML-serializable plain objects."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "model_dump"):
        return _normalize_for_dump(value.model_dump(mode="json"))
    if hasattr(value, "value"):
        return _normalize_for_dump(getattr(value, "value"))
    if isinstance(value, dict):
        return {str(k): _normalize_for_dump(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize_for_dump(item) for item in value]
    return str(value)


def _to_yaml_block(value: Any) -> str:
    plain = _normalize_for_dump(value)
    if plain in (None, {}, []):
        return "(empty)"
    return yaml.safe_dump(
        plain,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()


@dataclass
class StepTrace:
    """One step trace in a chat call timeline."""

    name: str
    started_at: str
    input_payload: dict[str, Any]
    _started_perf: float = field(repr=False)
    elapsed_ms: float | None = None
    output_payload: Any = None
    error: str | None = None


@dataclass
class ChatTraceCollector:
    """Collects all trace data during one `/chat` execution."""

    thread_id: str
    user_input: str
    mode_hint: str | None
    request_id: str | None = None
    trace_id: str = field(default_factory=lambda: uuid4().hex)
    started_at: str = field(default_factory=lambda: utc_now().isoformat())
    steps: list[StepTrace] = field(default_factory=list)
    final_result: dict[str, Any] | None = None
    error: str | None = None
    _started_perf: float = field(default_factory=perf_counter, repr=False)

    def start_step(
        self,
        *,
        name: str,
        input_payload: dict[str, Any] | None = None,
    ) -> int:
        step = StepTrace(
            name=name,
            started_at=utc_now().isoformat(),
            input_payload=input_payload or {},
            _started_perf=perf_counter(),
        )
        self.steps.append(step)
        return len(self.steps) - 1

    def end_step(
        self,
        step_index: int,
        *,
        output_payload: Any = None,
        error: str | None = None,
    ) -> None:
        if step_index < 0 or step_index >= len(self.steps):
            return
        step = self.steps[step_index]
        step.elapsed_ms = round((perf_counter() - step._started_perf) * 1000, 2)
        step.output_payload = output_payload
        step.error = error

    def mark_success(self, *, final_result: dict[str, Any]) -> None:
        self.final_result = final_result
        self.error = None

    def mark_error(self, *, error: str, final_result: dict[str, Any] | None = None) -> None:
        self.error = error
        self.final_result = final_result

    def total_elapsed_ms(self) -> float:
        return round((perf_counter() - self._started_perf) * 1000, 2)


class SessionTraceWriter:
    """Writes human-readable markdown trace logs grouped by thread/session."""

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        output_dir: str | Path | None = None,
    ) -> None:
        self.enabled = enabled if enabled is not None else _as_bool(os.getenv("TRACE_ENABLED"), True)
        configured = output_dir or os.getenv("TRACE_OUTPUT_DIR") or os.getenv("TRACE_FILE_PATH") or "runtime/traces"
        resolved = Path(configured).expanduser().resolve()
        if resolved.suffix:
            # Backward compatibility: old TRACE_FILE_PATH may contain a filename.
            resolved = resolved.parent
        self.output_dir = resolved
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

        logger.info(
            "trace.writer.init enabled=%s output_dir=%s",
            self.enabled,
            self.output_dir,
        )

    def _thread_file_path(self, thread_id: str) -> Path:
        return self.output_dir / f"{_safe_thread_id(thread_id)}.md"

    def _render_trace(self, collector: ChatTraceCollector) -> str:
        ended_at = utc_now().isoformat()
        lines: list[str] = [
            f"## Chat Call {collector.trace_id}",
            "",
            f"- request_id: {collector.request_id or 'N/A'}",
            f"- thread_id: {collector.thread_id}",
            f"- mode_hint: {collector.mode_hint or 'N/A'}",
            f"- started_at: {collector.started_at}",
            f"- ended_at: {ended_at}",
            f"- total_elapsed_ms: {collector.total_elapsed_ms()}",
            f"- has_error: {'yes' if collector.error else 'no'}",
            "",
            "### User Input",
            "```text",
            collector.user_input or "(empty)",
            "```",
            "",
            "### Steps",
        ]

        if not collector.steps:
            lines.extend(["(no steps)", ""])
        else:
            for index, step in enumerate(collector.steps, start=1):
                lines.extend(
                    [
                        f"#### {index}. {step.name}",
                        f"- started_at: {step.started_at}",
                        f"- elapsed_ms: {step.elapsed_ms}",
                        f"- error: {step.error or 'none'}",
                        "- input:",
                        "```yaml",
                        _to_yaml_block(step.input_payload),
                        "```",
                        "- output:",
                        "```yaml",
                        _to_yaml_block(step.output_payload),
                        "```",
                        "",
                    ]
                )

        lines.extend(
            [
                "### Final Result",
                "```yaml",
                _to_yaml_block(collector.final_result),
                "```",
                "",
                "### Final Error",
                "```text",
                collector.error or "none",
                "```",
                "",
                "---",
                "",
            ]
        )
        return "\n".join(lines)

    def write(self, collector: ChatTraceCollector) -> None:
        if not self.enabled:
            return

        target_file = self._thread_file_path(collector.thread_id)
        try:
            with self._lock:
                if not target_file.exists():
                    header = "\n".join(
                        [
                            f"# Session Trace: {collector.thread_id}",
                            "",
                            "This file stores all chat calls for this session (thread_id).",
                            "",
                            "---",
                            "",
                        ]
                    )
                    target_file.write_text(header, encoding="utf-8")

                payload = self._render_trace(collector)
                with target_file.open("a", encoding="utf-8") as fh:
                    fh.write(payload)
            logger.info(
                "trace.writer.write trace_id=%s thread_id=%s steps=%d has_error=%s file=%s",
                collector.trace_id,
                collector.thread_id,
                len(collector.steps),
                bool(collector.error),
                target_file,
            )
        except Exception as exc:  # pragma: no cover - trace writing should not break app flow
            logger.exception("trace.writer.failed trace_id=%s error=%s", collector.trace_id, exc)


# Backward compatibility alias.
JsonlTraceWriter = SessionTraceWriter


_TRACE_CONTEXT: ContextVar[ChatTraceCollector | None] = ContextVar("chat_trace_collector", default=None)


def set_active_trace_collector(collector: ChatTraceCollector) -> Token:
    return _TRACE_CONTEXT.set(collector)


def get_active_trace_collector() -> ChatTraceCollector | None:
    return _TRACE_CONTEXT.get()


def reset_active_trace_collector(token: Token) -> None:
    _TRACE_CONTEXT.reset(token)

