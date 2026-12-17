import importlib.util
import logging
import subprocess
import sys
from pathlib import Path

from voice_assistant import config as config_module
from voice_assistant.logging_setup import LOG_FILENAME, resolve_log_dir, setup_logging

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _flush(logger: logging.Logger) -> None:
    for handler in logger.handlers:
        try:
            handler.flush()
            handler.close()
        except Exception:
            pass


def test_log_dir_argument_overrides_env(monkeypatch, tmp_path):
    env_dir = tmp_path / "env-logs"
    arg_dir = tmp_path / "arg-logs"
    monkeypatch.setenv("VOICE_ASSISTANT_LOG_DIR", str(env_dir))
    assert resolve_log_dir() == env_dir
    assert resolve_log_dir(arg_dir) == arg_dir
    logger = setup_logging("sk-arg-dir-123456789", log_dir=arg_dir)
    logger.info("arg dir log")
    _flush(logger)
    assert (arg_dir / LOG_FILENAME).is_file()
    assert not (env_dir / LOG_FILENAME).exists()


def test_setup_logging_switching_dir_closes_previous_handler(tmp_path):
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    logger = setup_logging("sk-switch-123456789", log_dir=first_dir)
    logger.info("first message")
    logger = setup_logging("sk-switch-123456789", log_dir=second_dir)
    logger.info("second message")
    _flush(logger)
    first = (first_dir / LOG_FILENAME).read_text(encoding="utf-8")
    second = (second_dir / LOG_FILENAME).read_text(encoding="utf-8")
    assert "first message" in first and "second message" not in first
    assert "second message" in second and "first message" not in second


def test_resource_root_in_source_mode():
    assert config_module.resource_root() == config_module.project_root()


def test_installer_iss_has_utf8_bom_and_arch_x64_and_language_content():
    raw = (ROOT / "packaging" / "installer.iss").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "Inno Setup 6.2 需要 UTF-8 BOM 才能正确解析中文"
    text = raw.decode("utf-8-sig")
    assert "ArchitecturesAllowed=x64" in text
    assert "ArchitecturesInstallIn64BitMode=x64" in text
    assert (ROOT / "packaging" / "languages" / "ChineseSimplified.isl").read_bytes().startswith(b"\xef\xbb\xbf"), "语言文件需 UTF-8 BOM，否则 Inno Setup 6.2 按 GBK 解析出现乱码"
    assert (ROOT / "packaging" / "使用说明.txt").read_bytes().startswith(b"\xef\xbb\xbf")
    language = (ROOT / "packaging" / "languages" / "ChineseSimplified.isl").read_text(encoding="utf-8-sig")
    assert "下一步" in language or "安装" in language


def test_validate_dist_rejects_nested_env_and_missing_exe(tmp_path):
    build_dist = _load_script("build_dist.py")
    dist = tmp_path / "VoiceAssistant"
    dist.mkdir()
    problems = build_dist.validate_dist(dist)
    assert any("缺少可执行文件" in item for item in problems)
    assert any("音效资源" in item for item in problems)
    assert any("使用说明" in item for item in problems)
    nested = dist / "_internal" / "assets" / ".env.local"
    nested.parent.mkdir(parents=True)
    nested.write_text("SECRET=1", encoding="utf-8")
    assert any(".env.local" in item for item in build_dist.validate_dist(dist))


def test_smoke_frozen_missing_exe_returns_fail(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "smoke_frozen.py"), "--exe", str(tmp_path / "missing.exe")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    assert completed.returncode == 1
    assert "RESULT: FAIL" in completed.stdout


def test_find_iscc_respects_env_override(monkeypatch, tmp_path):
    build_installer = _load_script("build_installer.py")
    fake = tmp_path / "custom-ISCC.exe"
    fake.write_bytes(b"MZ")
    monkeypatch.setenv("ISCC_PATH", str(fake))
    assert build_installer.find_iscc() == fake
    monkeypatch.delenv("ISCC_PATH", raising=False)
