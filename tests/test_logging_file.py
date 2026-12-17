import logging
import os
import sys

import pytest

from voice_assistant.logging_setup import LOG_FILENAME, resolve_log_dir, setup_logging

SECRET = "sk-logging-test-secret-123456"


@pytest.fixture(autouse=True)
def _restore_quiet_logging():
    yield
    setup_logging(level=logging.CRITICAL, file_logging=False)


def _flush(logger: logging.Logger) -> None:
    for handler in logger.handlers:
        try:
            handler.flush()
            handler.close()
        except Exception:
            pass


def test_file_logging_writes_redacted_utf8_log(tmp_path):
    log_dir = tmp_path / "logs"
    logger = setup_logging(SECRET, log_dir=log_dir)
    logger.info("启动语音助手 中文日志")
    logger.warning("key=%s inline=sk-another-unregistered-9999", SECRET)
    try:
        raise RuntimeError(f"boom {SECRET}")
    except RuntimeError:
        logger.exception("对话处理异常")
    _flush(logger)

    log_path = log_dir / LOG_FILENAME
    assert log_path.is_file()
    content = log_path.read_text(encoding="utf-8")
    assert "启动语音助手 中文日志" in content
    assert "对话处理异常" in content
    assert SECRET not in content
    assert "sk-another-unregistered-9999" not in content
    assert "***" in content
    assert "Traceback" in content


def test_log_dir_env_override(monkeypatch, tmp_path):
    custom = tmp_path / "custom-logs"
    monkeypatch.setenv("VOICE_ASSISTANT_LOG_DIR", str(custom))
    assert resolve_log_dir() == custom
    logger = setup_logging("sk-env-log-123456789")
    logger.info("env dir log")
    _flush(logger)
    assert (custom / LOG_FILENAME).is_file()
    assert "env dir log" in (custom / LOG_FILENAME).read_text(encoding="utf-8")


def test_log_dir_falls_back_to_config_dir_logs(monkeypatch, tmp_path):
    monkeypatch.delenv("VOICE_ASSISTANT_LOG_DIR", raising=False)
    cfg = tmp_path / "cfg"
    monkeypatch.setenv("VOICE_ASSISTANT_CONFIG_DIR", str(cfg))
    assert resolve_log_dir() == cfg / "logs"


def test_unwritable_log_dir_degrades_without_crash(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("file", encoding="utf-8")
    logger = setup_logging("sk-unwritable-123456", log_dir=blocker / "logs")
    assert logger.handlers, "至少应保留终端日志或空处理器"
    logger.info("still works")
    logger.error("still works after error")


def test_log_rotation_keeps_limited_files(tmp_path):
    log_dir = tmp_path / "logs"
    logger = setup_logging("sk-rotate-123456789", log_dir=log_dir, max_bytes=300, backup_count=1)
    for index in range(60):
        logger.info("line %d 普通日志内容填充用于触发轮转", index)
    _flush(logger)
    files = sorted(path.name for path in log_dir.iterdir())
    assert LOG_FILENAME in files
    assert f"{LOG_FILENAME}.1" in files
    assert len(files) <= 2
    current = (log_dir / LOG_FILENAME).read_text(encoding="utf-8")
    assert "line 59" in current or "line 59" in (log_dir / f"{LOG_FILENAME}.1").read_text(encoding="utf-8")


def test_setup_logging_is_reentrant(tmp_path):
    log_dir = tmp_path / "logs"
    setup_logging("sk-reenter-123456789", log_dir=log_dir)
    logger = setup_logging("sk-reenter-123456789", log_dir=log_dir)
    file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
    assert len(file_handlers) == 1
    logger.info("reentrant ok")
    _flush(logger)
    content = (log_dir / LOG_FILENAME).read_text(encoding="utf-8")
    assert content.count("reentrant ok") == 1


def test_setup_logging_without_stderr_still_writes_file(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "stderr", None)
    log_dir = tmp_path / "logs"
    logger = setup_logging("sk-nostderr-123456", log_dir=log_dir)
    logger.error("windowed mode log")
    _flush(logger)
    assert "windowed mode log" in (log_dir / LOG_FILENAME).read_text(encoding="utf-8")
