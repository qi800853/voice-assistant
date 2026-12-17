"""本机键鼠与窗口执行层：所有 Computer Use 动作经此校验后交给后端。"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .logging_setup import get_logger

logger = get_logger("executor")

DEFAULT_BOUNDS = (1920, 1080)
RETRY_HINT = "再按住 Ctrl+Shift+Space 试一次"


@dataclass(frozen=True)
class ExecutionResult:
    ok: bool
    message: str


class ExecutorError(Exception):
    def __init__(self, user_message: str, hint: str = RETRY_HINT):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint


class PyAutoGuiBackend:
    def __init__(self) -> None:
        self._pyautogui: Any = None
        self._pyperclip: Any = None

    def _gui(self) -> Any:
        if self._pyautogui is None:
            import pyautogui

            pyautogui.PAUSE = 0.05
            pyautogui.FAILSAFE = True
            self._pyautogui = pyautogui
        return self._pyautogui

    def _clipboard(self) -> Any:
        if self._pyperclip is None:
            import pyperclip

            self._pyperclip = pyperclip
        return self._pyperclip

    def move(self, x: int, y: int) -> None:
        self._gui().moveTo(x, y, duration=0.1)

    def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> None:
        gui = self._gui()
        if clicks >= 2:
            gui.doubleClick(x, y, interval=0.12, button=button)
        else:
            gui.click(x, y, button=button)

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.3) -> None:
        gui = self._gui()
        gui.moveTo(x1, y1)
        gui.dragTo(x2, y2, duration=max(0.05, float(duration)))

    def scroll(self, amount: int, x: int | None = None, y: int | None = None) -> None:
        gui = self._gui()
        if x is not None and y is not None:
            gui.scroll(int(amount), x=int(x), y=int(y))
        else:
            gui.scroll(int(amount))

    def type_text(self, text: str) -> None:
        gui = self._gui()
        clipboard = self._clipboard()
        try:
            previous = clipboard.paste()
        except Exception:
            previous = None
        clipboard.copy(str(text))
        time.sleep(0.05)
        gui.hotkey("ctrl", "v")
        time.sleep(0.15)
        if previous is not None:
            try:
                clipboard.copy(previous)
            except Exception:
                pass

    def press_key(self, key: str) -> None:
        name = str(key).strip().lower()
        if not name:
            raise ValueError("按键为空")
        self._gui().press(name)

    def hotkey(self, keys: list[str]) -> None:
        names = [str(key).strip().lower() for key in keys if str(key).strip()]
        if not names:
            raise ValueError("组合键为空")
        self._gui().hotkey(*names)

    def open_app(self, app: str) -> None:
        name = str(app).strip().strip('"').strip("'")
        if not name:
            raise ValueError("应用名为空")
        if not sys.platform.startswith("win"):
            raise OSError("仅支持 Windows")
        os.startfile(name)  # type: ignore[attr-defined]

    def wait(self, seconds: float) -> None:
        time.sleep(seconds)


class Executor:
    def __init__(
        self,
        backend: Any = None,
        bounds: tuple[int, int] | None = None,
        bounds_provider: Callable[[], tuple[int, int]] | None = None,
    ):
        self._backend = backend or PyAutoGuiBackend()
        self._bounds = bounds
        self._bounds_provider = bounds_provider

    def screen_bounds(self) -> tuple[int, int]:
        if self._bounds_provider is not None:
            try:
                return self._bounds_provider()
            except Exception as exc:
                logger.warning("获取屏幕尺寸失败：%s", exc)
        if self._bounds is not None:
            return self._bounds
        return DEFAULT_BOUNDS

    def _validate_point(
        self, x: Any, y: Any, width: int, height: int, label: str = "坐标"
    ) -> tuple[tuple[int, int] | None, str]:
        try:
            xi, yi = int(x), int(y)
        except (TypeError, ValueError):
            return None, f"{label}无效：{x}, {y}"
        if not (0 <= xi < width and 0 <= yi < height):
            return None, f"{label} ({xi}, {yi}) 超出屏幕范围 {width}x{height}"
        return (xi, yi), ""

    def execute(self, action: str, **params: Any) -> ExecutionResult:
        action = str(action or "").strip().lower()
        width, height = self.screen_bounds()
        try:
            if action == "move":
                point, error = self._validate_point(params.get("x"), params.get("y"), width, height)
                if error:
                    return ExecutionResult(False, f"error: {error}")
                self._backend.move(point[0], point[1])
                return ExecutionResult(True, f"ok: 鼠标移动到 ({point[0]}, {point[1]})")
            if action in ("click", "double_click", "right_click"):
                point, error = self._validate_point(params.get("x"), params.get("y"), width, height)
                if error:
                    return ExecutionResult(False, f"error: {error}")
                if action == "right_click":
                    button, clicks = "right", 1
                elif action == "double_click":
                    button, clicks = str(params.get("button") or "left").lower(), 2
                else:
                    button = str(params.get("button") or "left").lower()
                    clicks = 2 if int(params.get("clicks") or 1) >= 2 else 1
                self._backend.click(point[0], point[1], button=button, clicks=clicks)
                label = "双击" if clicks == 2 else ("右键点击" if button == "right" else "点击")
                return ExecutionResult(True, f"ok: {label} ({point[0]}, {point[1]})")
            if action == "drag":
                start, error = self._validate_point(
                    params.get("x1"), params.get("y1"), width, height, "起点"
                )
                if error:
                    return ExecutionResult(False, f"error: {error}")
                end, error = self._validate_point(
                    params.get("x2"), params.get("y2"), width, height, "终点"
                )
                if error:
                    return ExecutionResult(False, f"error: {error}")
                duration = float(params.get("duration", 0.3))
                self._backend.drag(start[0], start[1], end[0], end[1], duration=duration)
                return ExecutionResult(
                    True, f"ok: 拖动 ({start[0]}, {start[1]}) → ({end[0]}, {end[1]})"
                )
            if action == "scroll":
                amount = int(params.get("amount", 0))
                if amount == 0:
                    return ExecutionResult(False, "error: 滚动量不能为 0")
                if params.get("x") is not None or params.get("y") is not None:
                    point, error = self._validate_point(
                        params.get("x"), params.get("y"), width, height
                    )
                    if error:
                        return ExecutionResult(False, f"error: {error}")
                    self._backend.scroll(amount, x=point[0], y=point[1])
                else:
                    self._backend.scroll(amount)
                return ExecutionResult(True, f"ok: 滚动 {amount} 格")
            if action == "type_text":
                text = str(params.get("text") or "")
                if not text:
                    return ExecutionResult(False, "error: 输入文本为空")
                self._backend.type_text(text)
                return ExecutionResult(True, f"ok: 已输入 {len(text)} 个字符")
            if action == "press_key":
                key = str(params.get("key") or "").strip()
                if not key:
                    return ExecutionResult(False, "error: 按键为空")
                self._backend.press_key(key)
                return ExecutionResult(True, f"ok: 按下 {key}")
            if action == "hotkey":
                raw_keys = params.get("keys") or []
                if isinstance(raw_keys, str):
                    raw_keys = raw_keys.replace("+", " ").split()
                keys = [str(key).strip() for key in raw_keys if str(key).strip()]
                if not keys:
                    return ExecutionResult(False, "error: 组合键为空")
                self._backend.hotkey(keys)
                return ExecutionResult(True, f"ok: 组合键 {'+'.join(keys)}")
            if action == "open_app":
                app = str(params.get("app") or "").strip()
                if not app:
                    return ExecutionResult(False, "error: 应用名为空")
                self._backend.open_app(app)
                return ExecutionResult(True, f"ok: 已尝试打开 {app}")
            if action == "wait":
                seconds = max(0.0, min(float(params.get("seconds", 1.0)), 10.0))
                self._backend.wait(seconds)
                return ExecutionResult(True, f"ok: 等待 {seconds:g} 秒")
            return ExecutionResult(False, f"error: 不支持的动作 {action}")
        except Exception as exc:
            logger.warning("执行动作 %s 失败：%s", action, exc)
            return ExecutionResult(False, f"error: 执行 {action} 失败：{exc}")
