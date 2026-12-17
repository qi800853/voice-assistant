import json
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QPushButton

from tests.helpers import make_pcm
from voice_assistant.audio import AudioPlayer, analyze_pcm, decode_wav, encode_wav, sound_path
from voice_assistant.config import (
    ConfigError,
    UserConfig,
    load_settings,
    load_user_config,
    resolve_config_dir,
    save_user_config,
)
from voice_assistant.hotkey_config import format_hotkey, normalize_hotkey
from voice_assistant.settings_ui import HotkeyRecorderEdit, SettingsDialog, qt_key_to_hotkey


def test_load_settings_survives_corrupt_config_and_falls_back_to_dotenv(monkeypatch, tmp_path):
    for name in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL", "DEEPSEEK_TTS_VOICE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("DEEPSEEK_API_KEY=sk-dotenv-fallback-123456\n", encoding="utf-8")
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("VOICE_ASSISTANT_CONFIG_DIR", str(cfg))
    settings = load_settings()
    assert settings.api_key == "sk-dotenv-fallback-123456"
    assert settings.api_key_source == "env_file"
    assert settings.voice_id == "stella"


def test_save_config_directory_error_and_no_temp_left(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("file", encoding="utf-8")
    with pytest.raises(ConfigError):
        save_user_config(UserConfig(api_key="sk-key-123456"), config_dir=blocker / "sub")
    cfg = tmp_path / "cfg"
    save_user_config(UserConfig(api_key="sk-key-123456", effect_volume=80), config_dir=cfg)
    assert not (cfg / "config.json.tmp").exists()
    payload = json.loads((cfg / "config.json").read_text(encoding="utf-8"))
    assert payload["effect_volume"] == 80
    assert "sk-key-123456" not in json.dumps(payload, ensure_ascii=False)


def test_resolve_config_dir_fallback_without_appdata(monkeypatch):
    monkeypatch.delenv("VOICE_ASSISTANT_CONFIG_DIR", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    expected = Path.home() / ".config" / "voice-assistant"
    assert resolve_config_dir() == expected


def test_hotkey_normalization_tolerates_whitespace_and_extra_plus():
    assert normalize_hotkey("  Ctrl +  Shift + Space ") == "ctrl+shift+space"
    assert format_hotkey("ctrl+alt+shift+up") == "Ctrl + Alt + Shift + Up"
    assert qt_key_to_hotkey(Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier) == "ctrl+up"
    assert qt_key_to_hotkey(Qt.Key.Key_PageDown, Qt.KeyboardModifier.AltModifier) == "alt+pagedown"


def test_hotkey_recorder_mouse_click_starts_and_modifier_only_stays_recording(qapp):
    edit = HotkeyRecorderEdit("ctrl+shift+space")
    edit.show()
    qapp.processEvents()
    QTest.mouseClick(edit, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert edit.recording is True
    invalids = []
    edit.invalid.connect(invalids.append)
    edit.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Control, Qt.KeyboardModifier.ControlModifier))
    assert invalids == [] and edit.recording is True
    edit.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_G, Qt.KeyboardModifier.NoModifier))
    assert invalids and "修饰键" in invalids[-1]
    assert edit.recording is True
    edit.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.AltModifier))
    assert edit.hotkey == "alt+space" and edit.text() == "Alt + Space" and edit.recording is False
    edit.close()


def test_settings_dialog_close_button_and_toggle_off_save(qapp):
    saved = []
    dialog = SettingsDialog(
        effective_api_key="sk-existing-123456",
        api_key_source="env_file",
        voice_id="tide",
        effect_volume=75,
        hotkey="ctrl+shift+f",
        autostart_enabled=True,
        on_save=saved.append,
    )
    dialog.show()
    qapp.processEvents()
    assert dialog.api_key_edit.placeholderText() == "已配置，留空保持不变"
    assert dialog.voice_combo.currentData() == "tide"
    assert dialog.volume_label.text() == "75%"
    assert dialog.hotkey_edit.text() == "Ctrl + Shift + F"
    assert dialog.autostart_checkbox.isChecked() is True

    close_btn = dialog.findChild(QPushButton, "settingsClose")
    close_btn.click()
    assert saved == []
    assert dialog.result() == QDialog.DialogCode.Rejected

    dialog2 = SettingsDialog(
        effective_api_key="sk-existing-123456",
        api_key_source="config",
        voice_id="tide",
        effect_volume=75,
        hotkey="ctrl+shift+f",
        autostart_enabled=True,
        on_save=saved.append,
    )
    dialog2.show()
    qapp.processEvents()
    dialog2.autostart_checkbox.setChecked(False)
    dialog2.save_button.click()
    assert len(saved) == 1
    assert saved[0].autostart is False
    assert saved[0].voice_id == "tide"
    assert saved[0].effect_volume == 75
    assert saved[0].hotkey == "ctrl+shift+f"
    dialog2.close()


def test_play_effect_applies_configured_volume(monkeypatch):
    original = decode_wav(sound_path("voice-start.wav").read_bytes())[2]
    _, rms_original = analyze_pcm(original)
    player = AudioPlayer(effect_volume=50)
    captured = []

    def fake_play_wav(data, stop_event=None):
        captured.append(data)
        return True

    player.play_wav = fake_play_wav
    player.play_effect(sound_path("voice-start.wav"))
    deadline = time.monotonic() + 2.0
    while not captured and time.monotonic() < deadline:
        time.sleep(0.01)
    assert captured, "音效未播放"
    _, rms_scaled = analyze_pcm(decode_wav(captured[0])[2])
    assert rms_scaled < rms_original * 0.6
    assert rms_scaled > rms_original * 0.4
