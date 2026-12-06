"""统一日志：控制台 + 文件（data/logs/app.log）。"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import BACKEND_ROOT, settings


def _log_dir() -> Path:
    p = Path(settings.log_dir)
    if not p.is_absolute():
        p = BACKEND_ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return p


def setup_logging() -> None:
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    root = logging.getLogger()
    if root.handlers:          # 避免重复初始化（uvicorn --reload / 测试）
        return
    root.setLevel(settings.log_level.upper())

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    root.addHandler(console)

    file_handler = RotatingFileHandler(_log_dir() / "app.log", maxBytes=5 * 1024 * 1024,
                                       backupCount=3, encoding="utf-8")
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
