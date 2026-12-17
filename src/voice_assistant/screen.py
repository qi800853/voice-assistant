"""屏幕截图与前台窗口信息采集，供 Computer Use 代理使用。"""

from __future__ import annotations

import base64
import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from typing import Any

from .logging_setup import get_logger

logger = get_logger("screen")

SCREEN_HINT = "请检查显示环境后再试"
LOCKED_MESSAGE = "当前桌面被锁屏或 UAC 提示占用，请先解锁电脑或处理提示后再试"
UAC_MESSAGE = "检测到 UAC 提示窗口，请先手动处理后再试"


class ScreenError(Exception):
    def __init__(self, user_message: str, hint: str = SCREEN_HINT):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint


@dataclass(frozen=True)
class WindowInfo:
    title: str
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    def describe(self) -> str:
        if not self.title and self.width == 0 and self.height == 0:
            return "无前台窗口"
        return f"「{self.title or '未命名窗口'}」位于 ({self.left},{self.top}) 大小 {self.width}x{self.height}"


@dataclass(frozen=True)
class Screenshot:
    width: int
    height: int
    png_bytes: bytes
    data_url: str

    def describe(self, window: WindowInfo | None = None) -> str:
        text = f"屏幕截图 {self.width}x{self.height}，原点在左上角，点击坐标使用该像素坐标。"
        if window is not None:
            text += f" 前台窗口：{window.describe()}。"
        return text

    def content_blocks(self, window: WindowInfo | None = None) -> list[dict[str, Any]]:
        return [
            {"type": "text", "text": self.describe(window)},
            {"type": "image_url", "image_url": {"url": self.data_url}},
        ]


def encode_data_url(png_bytes: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def _configure_user32() -> Any:
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user32.OpenInputDesktop.restype = wintypes.HANDLE
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.restype = wintypes.BOOL
    return user32


def foreground_window_info() -> WindowInfo | None:
    if not sys.platform.startswith("win"):
        return None
    try:
        user32 = _configure_user32()
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return WindowInfo(
            title=buffer.value.strip(),
            left=int(rect.left),
            top=int(rect.top),
            right=int(rect.right),
            bottom=int(rect.bottom),
        )
    except Exception as exc:
        logger.warning("获取前台窗口信息失败：%s", exc)
        return None


def desktop_block_reason() -> str | None:
    if not sys.platform.startswith("win"):
        return None
    try:
        user32 = _configure_user32()
        handle = user32.OpenInputDesktop(0, False, 0x0001)
        if not handle:
            return LOCKED_MESSAGE
        user32.CloseDesktop(handle)
        info = foreground_window_info()
        title = (info.title if info else "").lower()
        if any(token in title for token in ("用户账户控制", "user account control")):
            return UAC_MESSAGE
    except Exception as exc:
        logger.warning("检测桌面状态失败：%s", exc)
    return None


class ScreenCapture:
    def __init__(
        self,
        monitor_index: int = 1,
        grabber: Callable[[], tuple[int, int, bytes]] | None = None,
        block_check: Callable[[], str | None] | None = None,
        size_provider: Callable[[], tuple[int, int]] | None = None,
    ):
        self._monitor_index = monitor_index
        self._grabber = grabber
        self._block_check = block_check or desktop_block_reason
        self._size_provider = size_provider

    def blocked_reason(self) -> str | None:
        try:
            return self._block_check()
        except Exception as exc:
            logger.warning("检测桌面状态失败：%s", exc)
            return None

    def monitor_size(self) -> tuple[int, int]:
        if self._size_provider is not None:
            return self._size_provider()
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[self._monitor_index]
                return int(monitor["width"]), int(monitor["height"])
        except Exception as exc:
            logger.warning("获取屏幕尺寸失败：%s", exc)
            return (1920, 1080)

    def foreground_window(self) -> WindowInfo | None:
        return foreground_window_info()

    def screenshot(self) -> Screenshot:
        if self._grabber is not None:
            try:
                width, height, png_bytes = self._grabber()
            except Exception as exc:
                raise ScreenError("无法截图屏幕，请检查显示环境") from exc
            if not png_bytes:
                raise ScreenError("截图结果为空")
            return Screenshot(int(width), int(height), png_bytes, encode_data_url(png_bytes))
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[self._monitor_index]
                raw = sct.grab(monitor)
                png_bytes = mss.tools.to_png(raw.rgb, raw.size)
                return Screenshot(
                    int(monitor["width"]),
                    int(monitor["height"]),
                    png_bytes,
                    encode_data_url(png_bytes),
                )
        except Exception as exc:
            raise ScreenError("无法截图屏幕，请检查显示环境") from exc
