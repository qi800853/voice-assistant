"""全局热键 Ctrl+Shift+Space：按下开始、松开结束。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .logging_setup import get_logger

logger = get_logger("hotkey")

COMBO = frozenset({"ctrl", "shift", "space"})


class HotkeyTracker:
    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None]):
        self._on_press = on_press
        self._on_release = on_release
        self._pressed: set[str] = set()
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def key_down(self, name: str) -> None:
        if name not in COMBO:
            return
        self._pressed.add(name)
        if not self._active and COMBO <= self._pressed:
            self._active = True
            self._on_press()

    def key_up(self, name: str) -> None:
        if name not in COMBO:
            return
        self._pressed.discard(name)
        if self._active and not COMBO <= self._pressed:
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
    if key in {
        getattr(key_type, "ctrl", None),
        getattr(key_type, "ctrl_l", None),
        getattr(key_type, "ctrl_r", None),
    }:
        return "ctrl"
    if key in {
        getattr(key_type, "shift", None),
        getattr(key_type, "shift_l", None),
        getattr(key_type, "shift_r", None),
    }:
        return "shift"
    if key == getattr(key_type, "space", None):
        return "space"
    if getattr(key, "char", None) == " ":
        return "space"
    return None


class GlobalHotkey:
    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None]):
        self._tracker = HotkeyTracker(on_press, on_release)
        self._listener: Any = None
        self._keyboard: Any = None

    def start(self) -> None:
        from pynput import keyboard

        self._keyboard = keyboard
        self._listener = keyboard.Listener(on_press=self._handle_press, on_release=self._handle_release)
        self._listener.daemon = True
        self._listener.start()
        logger.info("全局热键已监听：Ctrl+Shift+Space")

    def stop(self) -> None:
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.stop()
            except Exception as exc:
                logger.warning("停止热键监听失败：%s", exc)
        self._tracker.reset(notify=False)

    def _handle_press(self, key: Any) -> None:
        name = _keyboard_name(key, self._keyboard)
        if name:
            self._tracker.key_down(name)

    def _handle_release(self, key: Any) -> None:
        name = _keyboard_name(key, self._keyboard)
        if name:
            self._tracker.key_up(name)
