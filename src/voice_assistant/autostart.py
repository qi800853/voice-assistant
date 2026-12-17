"""开机自启：HKCU Run 注册表项读写。"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "VoiceAssistant"
DEFAULT_HINT = "请在设置中重新保存一次开机自启"


class AutostartError(Exception):
    def __init__(self, user_message: str, hint: str = DEFAULT_HINT):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint


def default_launch_command(
    executable: str | None = None,
    frozen: bool | None = None,
    pythonw_exists: Callable[[Path], bool] | None = None,
) -> str:
    exe = executable or sys.executable
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if is_frozen:
        return f'"{exe}"'
    pythonw = Path(exe).with_name("pythonw.exe")
    exists = pythonw_exists or (lambda path: path.exists())
    runner = str(pythonw) if exists(pythonw) else exe
    return f'"{runner}" -m voice_assistant'


class WinRunRegistry:
    def get(self, name: str) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
                value, _ = winreg.QueryValueEx(key, name)
                return str(value)
        except FileNotFoundError:
            return None

    def set(self, name: str, value: str) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, name: str) -> None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


class AutostartManager:
    def __init__(
        self,
        command: str | None = None,
        registry: Any = None,
        value_name: str = VALUE_NAME,
    ):
        self._command = command or default_launch_command()
        self._registry = registry or WinRunRegistry()
        self._value_name = value_name

    @property
    def command(self) -> str:
        return self._command

    def is_enabled(self) -> bool:
        try:
            return self._registry.get(self._value_name) is not None
        except Exception:
            return False

    def set_enabled(self, enabled: bool) -> None:
        try:
            if enabled:
                self._registry.set(self._value_name, self._command)
            else:
                self._registry.delete(self._value_name)
        except Exception as exc:
            raise AutostartError("无法更新开机自启设置，请检查当前用户注册表权限") from exc
