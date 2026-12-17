import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from voice_assistant import app as app_module
from voice_assistant import config as config_module
from voice_assistant.audio import sound_path

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_frozen_resource_root_and_sound_path(monkeypatch, tmp_path):
    meipass = tmp_path / "bundle"
    (meipass / "assets" / "sounds").mkdir(parents=True)
    (meipass / "assets" / "sounds" / "voice-start.wav").write_bytes(b"RIFF")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    assert config_module.resource_root() == meipass
    assert sound_path("voice-start.wav") == meipass / "assets" / "sounds" / "voice-start.wav"
    assert sound_path("voice-start.wav").is_file()


def test_frozen_env_file_next_to_exe(monkeypatch, tmp_path):
    exe_dir = tmp_path / "install"
    work_dir = tmp_path / "work"
    exe_dir.mkdir()
    work_dir.mkdir()
    (exe_dir / ".env").write_text("DEEPSEEK_API_KEY=sk-frozen-env-key-123456\n", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "VoiceAssistant.exe"))
    monkeypatch.chdir(work_dir)
    for name in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL", "DEEPSEEK_TTS_VOICE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("VOICE_ASSISTANT_CONFIG_DIR", raising=False)
    settings = config_module.load_settings(load_env_file=True, config_dir=tmp_path / "cfg")
    assert settings.api_key == "sk-frozen-env-key-123456"
    assert settings.api_key_source == "env_file"
    assert os.environ.get("DEEPSEEK_API_KEY") is None


def _make_fake_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "VoiceAssistant"
    sounds = dist / "_internal" / "assets" / "sounds"
    sounds.mkdir(parents=True)
    (dist / "VoiceAssistant.exe").write_bytes(b"MZ")
    (sounds / "voice-start.wav").write_bytes(b"RIFF")
    (sounds / "voice-end.wav").write_bytes(b"RIFF")
    (dist / "使用说明.txt").write_text("说明", encoding="utf-8")
    return dist


def test_validate_dist_accepts_clean_dist_and_flags_prohibited_files(tmp_path):
    build_dist = _load_script("build_dist.py")
    dist = _make_fake_dist(tmp_path)
    assert build_dist.validate_dist(dist) == []

    (dist / ".env").write_text("DEEPSEEK_API_KEY=sk-should-not-ship", encoding="utf-8")
    (dist / "config.json").write_text("{}", encoding="utf-8")
    (dist / "_internal" / "private.key").write_text("k", encoding="utf-8")
    problems = build_dist.validate_dist(dist)
    assert any(".env" in item for item in problems)
    assert any("config.json" in item for item in problems)
    assert any("private.key" in item for item in problems)

    (dist / "_internal" / "assets" / "sounds" / "voice-end.wav").unlink()
    (dist / "使用说明.txt").unlink()
    problems = build_dist.validate_dist(dist)
    assert any("音效资源" in item for item in problems)
    assert any("使用说明" in item for item in problems)


def test_installer_script_is_chinese_per_user_and_prompts_on_uninstall():
    iss = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8-sig")
    for token in [
        "PrivilegesRequired=lowest",
        "DefaultDirName={localappdata}\\Programs\\{#MyAppDirName}",
        '#define MyAppDirName "VoiceAssistant"',
        'MessagesFile: "languages\\ChineseSimplified.isl"',
        "OutputBaseFilename=VoiceAssistant-Setup-{#MyAppVersion}",
        "InitializeUninstall(): Boolean",
        "UninstallSilent",
        "MsgBox(",
        "MB_DEFBUTTON2",
        "RegDeleteValue(HKEY_CURRENT_USER, 'Software\\Microsoft\\Windows\\CurrentVersion\\Run', 'VoiceAssistant')",
        "是否同时删除语音助手的用户设置与日志",
        "DelTree(ExpandConstant('{userappdata}\\VoiceAssistant')",
        "desktopicon",
    ]:
        assert token in iss, token
    assert (ROOT / "packaging" / "languages" / "ChineseSimplified.isl").stat().st_size > 1000
    assert (ROOT / "packaging" / "使用说明.txt").stat().st_size > 500
    assert (ROOT / "packaging" / "voice_assistant.spec").is_file()


def test_build_scripts_do_not_hardcode_venv_or_repo_paths():
    for relative in [
        "scripts/build_dist.py",
        "scripts/build_installer.py",
        "scripts/smoke_frozen.py",
        "scripts/pyinstaller_entry.py",
        "packaging/voice_assistant.spec",
        "packaging/installer.iss",
    ]:
        text = (ROOT / relative).read_text(encoding="utf-8-sig")
        assert ".venv" not in text, relative
        assert "C:\\语音助手" not in text, relative
        assert "C:/语音助手" not in text, relative
    entry = (ROOT / "scripts" / "pyinstaller_entry.py").read_text(encoding="utf-8")
    assert "from voice_assistant.app import main" in entry
    assert "raise SystemExit(main())" in entry


def test_readme_and_usage_guide_cover_required_topics_and_no_secret():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    guide = (ROOT / "packaging" / "使用说明.txt").read_text(encoding="utf-8")
    for text in (readme, guide):
        for keyword in ["安装", "DeepSeek API Key", "设置", "热键", "开机", "日志", "卸载", "删除"]:
            assert keyword in text, keyword
        assert not re.search(r"sk-[A-Za-z0-9]{20,}", text)
    for keyword in [
        "scripts/build_dist.py",
        "scripts/smoke_frozen.py",
        "scripts/build_installer.py",
        "VoiceAssistant-Setup-0.1.0.exe",
        "打开日志文件夹",
        "%APPDATA%\\VoiceAssistant",
    ]:
        assert keyword in readme, keyword
    for keyword in ["VoiceAssistant-Setup-0.1.0.exe", "VoiceAssistant.exe", "打开日志文件夹", "卸载", "常见错误"]:
        assert keyword in guide, keyword


def test_open_log_folder_uses_log_dir_and_never_crashes(monkeypatch, tmp_path):
    folder = tmp_path / "logs"
    monkeypatch.setenv("VOICE_ASSISTANT_LOG_DIR", str(folder))
    opened = []
    monkeypatch.setattr(app_module.os, "startfile", lambda target: opened.append(target))
    assert app_module.open_log_folder() is True
    assert folder.is_dir()
    assert opened == [str(folder)]

    def boom(target):
        raise OSError("cannot open")

    monkeypatch.setattr(app_module.os, "startfile", boom)
    assert app_module.open_log_folder() is False


def test_frozen_smoke_if_dist_built():
    exe = ROOT / "dist" / "VoiceAssistant" / "VoiceAssistant.exe"
    if not exe.is_file():
        pytest.skip("dist 未构建")
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "smoke_frozen.py"), "--timeout", "20"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RESULT: PASS" in completed.stdout
    assert "启动语音助手" in completed.stdout
    assert "全局热键已监听" in completed.stdout
