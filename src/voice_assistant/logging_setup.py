"""日志配置与密钥脱敏：stderr + 本地轮转文件，任何对外文本都经过 redact。"""

from __future__ import annotations

import logging
import os
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
_registered_secrets: set[str] = set()

LOG_FILENAME = "voice-assistant.log"
LOG_DIR_ENV = "VOICE_ASSISTANT_LOG_DIR"
DEFAULT_LOG_MAX_BYTES = 1_000_000
DEFAULT_LOG_BACKUP_COUNT = 3


def register_secret(value: str | None) -> None:
    if value:
        _registered_secrets.add(value)


def redact(text: str) -> str:
    out = str(text or "")
    for secret in sorted(_registered_secrets, key=len, reverse=True):
        out = out.replace(secret, "***")
    return _SECRET_PATTERN.sub("sk-***", out)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def resolve_log_dir(log_dir: str | Path | None = None) -> Path:
    if log_dir is not None:
        return Path(log_dir)
    env_dir = (os.environ.get(LOG_DIR_ENV) or "").strip()
    if env_dir:
        return Path(env_dir)
    from .config import resolve_config_dir

    return resolve_config_dir() / "logs"


def setup_logging(
    api_key: str | None = None,
    level: int = logging.INFO,
    *,
    log_dir: str | Path | None = None,
    file_logging: bool = True,
    max_bytes: int = DEFAULT_LOG_MAX_BYTES,
    backup_count: int = DEFAULT_LOG_BACKUP_COUNT,
) -> logging.Logger:
    register_secret(api_key)
    logger = logging.getLogger("voice_assistant")
    logger.setLevel(level)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass
    formatter = RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handlers: list[logging.Handler] = []
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        handlers.append(stream_handler)
    if file_logging:
        try:
            target_dir = resolve_log_dir(log_dir)
            target_dir.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                target_dir / LOG_FILENAME,
                maxBytes=max(1, int(max_bytes)),
                backupCount=max(0, int(backup_count)),
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            handlers.append(file_handler)
        except OSError:
            if handlers:
                logger.warning("无法写入本地日志文件，已降级为仅终端日志")
    if not handlers:
        handlers.append(logging.NullHandler())
    for handler in handlers:
        logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"voice_assistant.{name}")
