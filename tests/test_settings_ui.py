import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit

from voice_assistant.config import ConfigError
from voice_assistant.hotkey_config import HotkeyConfigError
from voice_assistant.settings_ui import HotkeyRecorderEdit, SettingsDialog, SettingsFormData, qt_key_to_hotkey


def test_qt_key_to_hotkey_mapping():
    assert (
        qt_key_to_hotkey(Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        == "ctrl+shift+f"
    )
    assert qt_key_to_hotkey(Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier) == "ctrl+space"
    assert qt_key_to_hotkey(Qt.Key.Key_5, Qt.KeyboardModifier.AltModifier) == "alt+5"
    assert qt_key_to_hotkey(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier) == "ctrl+enter"
    assert qt_key_to_hotkey(Qt.Key.Key_F12, Qt.KeyboardModifier.ShiftModifier) == "shift+f12"
    assert qt_key_to_hotkey(Qt.Key.Key_Control, Qt.KeyboardModifier.ControlModifier) is None
    with pytest.raises(HotkeyConfigError):
        qt_key_to_hotkey(Qt.Key.Key_F, Qt.KeyboardModifier.NoModifier)
    with pytest.raises(HotkeyConfigError):
        qt_key_to_hotkey(Qt.Key.Key_Escape, Qt.KeyboardModifier.ControlModifier)


def _press(edit, key, modifiers=Qt.KeyboardModifier.NoModifier):
    edit.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, modifiers))


def test_hotkey_recorder_records_cancels_and_reports_invalid(qapp):
    edit = HotkeyRecorderEdit("ctrl+shift+space")
    edit.show()
    qapp.processEvents()
    assert edit.text() == "Ctrl + Shift + Space"
    assert edit.recording is False

    edit.begin_recording()
    assert edit.recording is True
    assert "请按下" in edit.text()
    _press(edit, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert edit.hotkey == "ctrl+shift+f"
    assert edit.text() == "Ctrl + Shift + F"
    assert edit.recording is False

    cancels = []
    edit.cancelled.connect(lambda: cancels.append(1))
    edit.begin_recording()
    _press(edit, Qt.Key.Key_Escape)
    assert edit.hotkey == "ctrl+shift+f"
    assert edit.text() == "Ctrl + Shift + F"
    assert edit.recording is False
    assert cancels == [1]

    invalids = []
    edit.invalid.connect(invalids.append)
    edit.begin_recording()
    _press(edit, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
    assert edit.hotkey == "ctrl+left" and edit.text() == "Ctrl + Left"
    edit.begin_recording()
    _press(edit, Qt.Key.Key_F13, Qt.KeyboardModifier.ControlModifier)
    assert invalids and "不支持" in invalids[-1]
    assert edit.recording is True
    assert "无效" in edit.text()
    edit.begin_recording()
    _press(edit, Qt.Key.Key_Shift, Qt.KeyboardModifier.ShiftModifier)
    assert edit.recording is True
    assert "主键" in edit.text()
    edit.close()


def test_hotkey_recorder_focus_and_shortcut_override(qapp):
    edit = HotkeyRecorderEdit("ctrl+shift+space")
    edit.show()
    qapp.processEvents()
    assert edit.recording is False
    qapp.sendEvent(edit, QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason))
    assert edit.recording is True
    override = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert edit.event(override) is True
    assert override.isAccepted()
    edit.cancel_recording()
    plain = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    edit.event(plain)
    assert not plain.isAccepted()
    edit.close()


def _dialog(qapp, **overrides):
    data = dict(
        effective_api_key="sk-existing-key-123456",
        api_key_source="config",
        voice_id="stella",
        effect_volume=60,
        hotkey="ctrl+shift+space",
        autostart_enabled=False,
        on_test_volume=None,
        on_save=None,
    )
    data.update(overrides)
    dialog = SettingsDialog(**data)
    dialog.show()
    qapp.processEvents()
    return dialog


def test_dialog_builds_fields_and_saves_form(qapp):
    saved: list[SettingsFormData] = []
    dialog = _dialog(qapp, on_save=saved.append)
    assert dialog.api_key_edit.echoMode() == QLineEdit.EchoMode.Password
    assert dialog.api_key_edit.placeholderText() == "已配置，留空保持不变"
    assert dialog.voice_combo.currentData() == "stella"
    assert dialog.volume_label.text() == "60%"
    assert dialog.hotkey_edit.text() == "Ctrl + Shift + Space"
    assert dialog.autostart_checkbox.isChecked() is False
    chip = dialog.findChild(QLabel, "settingsChip")
    assert chip.text() == "DPAPI 已加密"

    dialog.api_key_edit.setText("  sk-new-key-123456  ")
    dialog.voice_combo.setCurrentIndex(dialog.voice_combo.findData("tide"))
    dialog.volume_slider.setValue(50)
    assert dialog.volume_label.text() == "50%"
    dialog.autostart_checkbox.setChecked(True)
    dialog.hotkey_edit.begin_recording()
    _press(dialog.hotkey_edit, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
    dialog.save_button.click()

    assert len(saved) == 1
    form = saved[0]
    assert form.api_key == "sk-new-key-123456"
    assert form.voice_id == "tide"
    assert form.effect_volume == 50
    assert form.hotkey == "ctrl+alt+f"
    assert form.autostart is True
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.saved_form == form
    dialog.close()


def test_dialog_blank_key_keeps_existing_and_env_source_placeholder(qapp):
    saved = []
    dialog = _dialog(qapp, effective_api_key="sk-existing-123456", api_key_source="env", on_save=saved.append)
    assert dialog.api_key_edit.placeholderText() == "环境变量已配置，留空保持不变"
    dialog.save_button.click()
    assert len(saved) == 1 and saved[0].api_key is None
    dialog.close()


def test_dialog_requires_key_when_none_configured_and_cancel_discards(qapp):
    saved = []
    dialog = _dialog(qapp, effective_api_key=None, api_key_source=None, on_save=saved.append)
    assert dialog.api_key_edit.placeholderText() == "sk-..."
    chip = dialog.findChild(QLabel, "settingsChip")
    assert chip.text() == "未配置" and chip.property("configured") == "false"
    dialog.save_button.click()
    assert saved == []
    assert dialog.error_label.isVisible()
    assert "请填写 DeepSeek API Key" in dialog.error_label.text()
    dialog.api_key_edit.setText("sk-new-key-123456")
    dialog.cancel_button.click()
    assert saved == []
    assert dialog.result() == QDialog.DialogCode.Rejected
    dialog.close()


def test_dialog_blocks_save_while_recording_and_displays_save_errors(qapp):
    saved = []

    def failing_save(form):
        raise ConfigError("无法保存设置文件，请检查用户目录权限", hint="请重试")

    dialog = _dialog(qapp, on_save=failing_save)
    dialog.hotkey_edit.begin_recording()
    dialog.save_button.click()
    assert dialog.error_label.isVisible()
    assert "请先完成热键录制" in dialog.error_label.text()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert saved == []

    dialog.hotkey_edit.cancel_recording()
    dialog.save_button.click()
    assert "无法保存设置文件" in dialog.error_label.text()
    assert "请重试" in dialog.error_label.text()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert dialog.saved_form is None
    dialog.close()


def test_dialog_volume_preview_button_calls_handler(qapp):
    calls = []
    dialog = _dialog(qapp, on_test_volume=calls.append)
    dialog.volume_slider.setValue(35)
    dialog.test_button.click()
    assert calls == [35]
    dialog.close()
