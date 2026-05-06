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
    """把环境变量里的布尔开关解析成真正的 bool，非法值回退到默认值。"""
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _normalize_for_dump(value: Any) -> Any:
    """把 trace 中可能出现的复杂对象压平成 YAML 能稳定输出的基础类型。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "model_dump"):
        # Pydantic 模型直接转 JSON 模式，避免 datetime、Enum 等对象在 trace 中不可读。
        return _normalize_for_dump(value.model_dump(mode="json"))
    if hasattr(value, "value"):
        # Enum 等值对象只保留业务值，减少 trace 噪音。
        return _normalize_for_dump(getattr(value, "value"))
    if isinstance(value, dict):
        return {str(k): _normalize_for_dump(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize_for_dump(item) for item in value]
    return str(value)


def _to_yaml_block(value: Any) -> str:
    """把任意输入/输出载荷渲染成可读 YAML 片段，空值用显式占位符。"""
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
    """一次请求里的单个步骤记录，通常对应参数校验、LLM 调用或归档处理。"""

    name: str
    started_at: str
    input_payload: dict[str, Any]
    _started_perf: float = field(repr=False)
    elapsed_ms: float | None = None
    output_payload: Any = None
    error: str | None = None


@dataclass
class ChatTraceCollector:
    """收集一次 HTTP/WS 聊天请求从开始到结束的完整 trace 状态。"""

    thread_id: str
    user_input: str
    mode_hint: str | None
    request_id: str | None = None
    trace_id: str = field(default_factory=lambda: uuid4().hex)
    started_at: str = field(default_factory=lambda: utc_now().isoformat())
    steps: list[StepTrace] = field(default_factory=list)
    # final_result 和 error 互相配合描述最终状态：成功时 error 为 None，失败时仍尽量保留可返回内容。
    final_result: dict[str, Any] | None = None
    error: str | None = None
    _started_perf: float = field(default_factory=perf_counter, repr=False)

    def start_step(
        self,
        *,
        name: str,
        input_payload: dict[str, Any] | None = None,
    ) -> int:
        """开始记录一个步骤，并返回步骤下标，调用方稍后用它结束同一步骤。"""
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
        """结束指定步骤；无效下标直接忽略，避免 trace 本身影响主流程。"""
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
        """返回从 collector 创建到当前时刻的总耗时，单位毫秒。"""
        return round((perf_counter() - self._started_perf) * 1000, 2)


class SessionTraceWriter:
    """把一次请求的 collector 渲染为 Markdown，并写成一个独立对象。"""

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        output_dir: str | Path | None = None,
        trace_storage: TraceStorage | None = None,
    ) -> None:
        self.enabled = enabled if enabled is not None else _as_bool(os.getenv("TRACE_ENABLED"), True)
        if trace_storage is not None:
            # 应用启动时会注入基于项目 storage 配置的 TraceStorage，此路径可直接写 MinIO。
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
        """把 collector 渲染成面向人工排查的 Markdown 文本。"""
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
                # 每个步骤都保留输入和输出，便于之后判断错误来自 prompt、模型响应还是服务层处理。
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
        """保存 trace；任何存储异常都只写日志，不阻断用户正在进行的聊天请求。"""
        if not self.enabled:
            return

        try:
            with self._lock:
                # TraceStorage 采用“一次调用一个对象”的模型，避免多个请求并发追加同一个文件。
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


# 兼容旧代码中的 JsonlTraceWriter 名称；当前实现已经不再写 jsonl，而是写 Markdown 对象。
JsonlTraceWriter = SessionTraceWriter


_TRACE_CONTEXT: ContextVar[ChatTraceCollector | None] = ContextVar("chat_trace_collector", default=None)


def set_active_trace_collector(collector: ChatTraceCollector) -> Token:
    """把当前请求的 collector 放进上下文，供更深层节点读取并补充步骤信息。"""
    return _TRACE_CONTEXT.set(collector)


def get_active_trace_collector() -> ChatTraceCollector | None:
    """读取当前上下文中的 collector；没有活动请求时返回 None。"""
    return _TRACE_CONTEXT.get()


def reset_active_trace_collector(token: Token) -> None:
    """请求结束后恢复上下文，防止异步/并发请求之间串 trace。"""
    _TRACE_CONTEXT.reset(token)



