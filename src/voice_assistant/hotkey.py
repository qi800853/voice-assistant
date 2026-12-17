"""全局热键：按下组合开始、松开组合结束（组合可由设置配置）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .hotkey_config import DEFAULT_HOTKEY, combo_keys, normalize_hotkey
from .logging_setup import get_logger

logger = get_logger("hotkey")

_PYNPUT_NAMES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ctrl", ("ctrl", "ctrl_l", "ctrl_r")),
    ("alt", ("alt", "alt_l", "alt_r", "alt_gr")),
    ("shift", ("shift", "shift_l", "shift_r")),
    ("space", ("space",)),
    ("tab", ("tab",)),
    ("enter", ("enter", "return")),
    ("backspace", ("backspace",)),
    ("delete", ("delete",)),
    ("esc", ("esc",)),
    ("up", ("up",)),
    ("down", ("down",)),
    ("left", ("left",)),
    ("right", ("right",)),
    ("home", ("home",)),
    ("end", ("end",)),
    ("pageup", ("page_up", "pgup")),
    ("pagedown", ("page_down", "pgdn")),
    ("insert", ("insert",)),
)


class HotkeyTracker:
    def __init__(
        self,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        hotkey: str = DEFAULT_HOTKEY,
    ):
        self._on_press = on_press
        self._on_release = on_release
        self._combo = combo_keys(hotkey)
        self._pressed: set[str] = set()
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def key_down(self, name: str) -> None:
        if name not in self._combo:
            return
        self._pressed.add(name)
        if not self._active and self._combo <= self._pressed:
            self._active = True
            self._on_press()

    def key_up(self, name: str) -> None:
        if name not in self._combo:
            return
        self._pressed.discard(name)
        if self._active and not self._combo <= self._pressed:
            self._active = False
            self._on_release()

    def reset(self, notify: bool = False) -> None:
        self._pressed.clear()
        if self._active:
            self._active = False
            if notify:
                self._on_release()


def _keyboard_name(key: Any, keyboard: Any) -> str | None:
    key_type = keyboard.Key
    for name, attribute_names in _PYNPUT_NAMES:
        for attribute in attribute_names:
            candidate = getattr(key_type, attribute, None)
            if candidate is not None and key == candidate:
                return name
    char = getattr(key, "char", None)
    if isinstance(char, str):
        if char == " ":
            return "space"
        if len(char) == 1 and char.isascii() and char.isalnum():
            return char.lower()
    key_value = getattr(key, "vk", None)
    if not isinstance(key_value, int):
        value = getattr(key, "value", None)
        if isinstance(value, int):
            key_value = value
        elif value is not None and isinstance(getattr(value, "vk", None), int):
            key_value = value.vk
    if isinstance(key_value, int):
        if 0x30 <= key_value <= 0x39:
            return chr(key_value)
        if 0x41 <= key_value <= 0x5A:
            return chr(key_value).lower()
        if 0x70 <= key_value <= 0x7B:
            return f"f{key_value - 0x6F}"
    return None


class GlobalHotkey:
    def __init__(
        self,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        hotkey: str = DEFAULT_HOTKEY,
    ):
        self._on_press = on_press
        self._on_release = on_release
        self._hotkey = normalize_hotkey(hotkey)
        self._tracker = HotkeyTracker(on_press, on_release, self._hotkey)
        self._listener: Any = None
        self._keyboard: Any = None

    @property
    def hotkey(self) -> str:
        return self._hotkey

    def start(self) -> None:
        if self._listener is not None:
            return
        from pynput import keyboard

        self._keyboard = keyboard
        self._listener = keyboard.Listener(on_press=self._handle_press, on_release=self._handle_release)
        self._listener.daemon = True
        self._listener.start()
        logger.info("全局热键已监听：%s", self._hotkey)

    def stop(self) -> None:
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.stop()
            except Exception as exc:
                logger.warning("停止热键监听失败：%s", exc)
        self._tracker.reset(notify=False)

    def set_hotkey(self, hotkey: str) -> None:
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.stop()
            except Exception as exc:
                logger.warning("停止热键监听失败：%s", exc)
        self._hotkey = normalize_hotkey(hotkey)
        self._tracker = HotkeyTracker(self._on_press, self._on_release, self._hotkey)
        self._tracker.reset(notify=False)
        self.start()

    def _handle_press(self, key: Any) -> None:
        name = _keyboard_name(key, self._keyboard)
        if name:
            self._tracker.key_down(name)

    def _handle_release(self, key: Any) -> None:
        name = _keyboard_name(key, self._keyboard)
        if name:
            self._tracker.key_up(name)
