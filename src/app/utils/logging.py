from __future__ import annotations

import logging
import os

DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
DEFAULT_LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _resolve_level(level: str | int | None) -> int:
    """将字符串/数字日志级别统一解析为 logging level。"""
    if isinstance(level, int):
        return level
    if isinstance(level, str) and level.strip():
        normalized = level.strip().upper()
        return getattr(logging, normalized, logging.INFO)

    env_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    return getattr(logging, env_level, logging.INFO)


def configure_logging(level: str | int | None = None) -> None:
    """初始化全局日志配置（幂等）。"""
    root_logger = logging.getLogger()
    root_logger.setLevel(_resolve_level(level))

    formatter = logging.Formatter(
        fmt=DEFAULT_LOG_FORMAT,
        datefmt=DEFAULT_LOG_DATE_FORMAT,
    )

    # 运行在 uvicorn 等环境时 root 可能已存在 handler，复用并覆盖为统一简洁格式。
    if root_logger.handlers:
        for handler in root_logger.handlers:
            handler.setFormatter(formatter)
        return

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """获取模块 logger，确保日志系统已完成初始化。"""
    configure_logging()
    return logging.getLogger(name)
