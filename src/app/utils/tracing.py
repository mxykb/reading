from __future__ import annotations

import os
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import yaml

from app.services.trace_storage import TraceStorage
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
    """Write one human-readable markdown object per chat call."""

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        output_dir: str | Path | None = None,
        trace_storage: TraceStorage | None = None,
    ) -> None:
        self.enabled = enabled if enabled is not None else _as_bool(os.getenv("TRACE_ENABLED"), True)
        if trace_storage is not None:
            self.trace_storage = trace_storage
        else:
            configured = output_dir or os.getenv("TRACE_OUTPUT_DIR") or os.getenv("TRACE_FILE_PATH") or "runtime/storage"
            resolved = Path(configured).expanduser().resolve()
            if resolved.suffix:
                # Backward compatibility: old TRACE_FILE_PATH may contain a filename.
                resolved = resolved.parent
            # 默认仍走本地，方便单测和脱离应用装配时的轻量运行；
            # 真正应用启动会显式注入基于项目 storage 配置的 TraceStorage。
            self.trace_storage = TraceStorage(
                {
                    "storage": {
                        "backend": "local",
                        "local_dir": str(resolved),
                        "minio": {
                            "object_prefix": str(os.getenv("TRACE_OBJECT_PREFIX") or "reading-growth"),
                        },
                    }
                }
            )
        self._lock = Lock()

        logger.info(
            "初始化追踪写入器：是否启用：%s 存储后端：%s 本地目录：%s",
            self.enabled,
            self.trace_storage.backend,
            self.trace_storage.local_dir,
        )

    def _render_trace(self, collector: ChatTraceCollector) -> str:
        ended_at = utc_now().isoformat()
        lines: list[str] = [
            f"调用ID: {collector.trace_id}",
            f"请求ID: {collector.request_id or 'N/A'}",
            f"会话ID: {collector.thread_id}",
            f"模式提示: {collector.mode_hint or 'N/A'}",
            f"开始时间: {collector.started_at}",
            f"结束时间: {ended_at}",
            f"总耗时(ms): {collector.total_elapsed_ms()}",
            f"是否有错误: {'是' if collector.error else '否'}",
            "",
            "用户输入:",
            collector.user_input or "(empty)",
            "",
            "步骤明细:",
        ]

        if not collector.steps:
            lines.extend(["无", ""])
        else:
            for index, step in enumerate(collector.steps, start=1):
                lines.extend(
                    [
                        f"[{index}] {step.name}",
                        f"开始时间: {step.started_at}",
                        f"耗时(ms): {step.elapsed_ms}",
                        f"错误: {step.error or '无'}",
                        "输入:",
                        _to_yaml_block(step.input_payload),
                        "输出:",
                        _to_yaml_block(step.output_payload),
                        "",
                    ]
                )

        lines.extend(
            [
                "最终结果:",
                _to_yaml_block(collector.final_result),
                "",
                "最终错误:",
                collector.error or "无",
                "",
                "=" * 80,
                "",
            ]
        )
        return "\n".join(lines)

    def write(self, collector: ChatTraceCollector) -> None:
        if not self.enabled:
            return

        try:
            with self._lock:
                payload = self._render_trace(collector)
                stored = self.trace_storage.save_trace(
                    thread_id=collector.thread_id,
                    trace_id=collector.trace_id,
                    request_id=collector.request_id,
                    created_at=datetime.fromisoformat(collector.started_at),
                    content=payload.encode("utf-8"),
                )
            logger.info(
                "写入追踪日志：追踪ID：%s 线程：%s 步骤数：%d 有错误：%s 对象：%s",
                collector.trace_id,
                collector.thread_id,
                len(collector.steps),
                bool(collector.error),
                stored.object_name,
            )
        except Exception as exc:  # pragma: no cover - trace writing should not break app flow
            logger.exception("写入追踪日志失败：追踪ID：%s 错误：%s", collector.trace_id, exc)


# Backward compatibility alias.
JsonlTraceWriter = SessionTraceWriter


_TRACE_CONTEXT: ContextVar[ChatTraceCollector | None] = ContextVar("chat_trace_collector", default=None)


def set_active_trace_collector(collector: ChatTraceCollector) -> Token:
    return _TRACE_CONTEXT.set(collector)


def get_active_trace_collector() -> ChatTraceCollector | None:
    return _TRACE_CONTEXT.get()


def reset_active_trace_collector(token: Token) -> None:
    _TRACE_CONTEXT.reset(token)



