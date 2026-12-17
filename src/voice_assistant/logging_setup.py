"""日志配置与密钥脱敏：任何对外文本都经过 redact。"""

from __future__ import annotations

import logging
import re
import sys

_SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
_registered_secrets: set[str] = set()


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


def setup_logging(api_key: str | None = None, level: int = logging.INFO) -> logging.Logger:
    register_secret(api_key)
    logger = logging.getLogger("voice_assistant")
    logger.setLevel(level)
    logger.propagate = False
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"voice_assistant.{name}")
