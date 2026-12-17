from PySide6.QtWidgets import QLabel

from voice_assistant import hotkey as hotkey_module
from voice_assistant.app import _make_tray_icon
from voice_assistant.hud import HudWindow
from voice_assistant.models import STATE_ERROR, STATE_SPEAKING, STATE_THINKING, HudUpdate


def test_apply_before_show_repositions_bottom_center(qapp):
    hud = HudWindow()
    hud.apply_update(HudUpdate(state=STATE_SPEAKING, transcript="问", answer="答"))
    hud.show()
    qapp.processEvents()
    qapp.processEvents()
    screen = qapp.primaryScreen().availableGeometry()
    center_x = hud.x() + hud.width() // 2
    assert abs(center_x - (screen.x() + screen.width() // 2)) <= 2
    assert hud.y() + hud.height() <= screen.y() + screen.height()
    hud.close()


def test_thinking_without_transcript_and_error_without_hint_hide_sub(qapp):
    hud = HudWindow()
    hud.show()
    qapp.processEvents()
    sub = hud.findChild(QLabel, "hudSub")
    label = hud.findChild(QLabel, "hudLabel")

    hud.apply_update(HudUpdate(state=STATE_THINKING))
    assert not sub.isVisible()

    hud.apply_update(HudUpdate(state=STATE_ERROR, message="出错了"))
    assert not sub.isVisible()
    assert label.text() == "出错了"

    hud.apply_update(HudUpdate(state=STATE_ERROR, message="出错了", hint="请检查配置"))
    assert sub.isVisible() and sub.text() == "请检查配置"
    assert sub.wordWrap()
    hud.close()


def test_tray_icon_is_created(qapp):
    icon = _make_tray_icon()
    assert not icon.isNull()


def test_global_hotkey_key_name_mapping():
    from pynput import keyboard

    for key in (keyboard.Key.ctrl_l, keyboard.Key.ctrl_r):
        assert hotkey_module._keyboard_name(key, keyboard) == "ctrl"
    for key in (keyboard.Key.shift_l, keyboard.Key.shift_r):
        assert hotkey_module._keyboard_name(key, keyboard) == "shift"
    assert hotkey_module._keyboard_name(keyboard.Key.space, keyboard) == "space"
    assert hotkey_module._keyboard_name(keyboard.KeyCode.from_char(" "), keyboard) == "space"
    assert hotkey_module._keyboard_name(keyboard.KeyCode.from_char("a"), keyboard) == "a"
    assert hotkey_module._keyboard_name(keyboard.KeyCode.from_char("5"), keyboard) == "5"
    assert hotkey_module._keyboard_name(keyboard.KeyCode.from_char("/"), keyboard) is None
    assert hotkey_module._keyboard_name(keyboard.Key.esc, keyboard) == "esc"
