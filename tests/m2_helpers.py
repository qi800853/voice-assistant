from __future__ import annotations

import copy
import json
import threading
from typing import Any

from voice_assistant.deepseek import AssistantTurn, ToolCall
from voice_assistant.screen import Screenshot, WindowInfo, encode_data_url

PNG_STUB = b"\x89PNG\r\n\x1a\nstub"
DATA_URL = encode_data_url(PNG_STUB)


class FakeScreen:
    def __init__(
        self,
        width: int = 1920,
        height: int = 1080,
        blocked: str | None = None,
        title: str = "记事本",
        png_bytes: bytes = PNG_STUB,
    ):
        self.width = width
        self.height = height
        self.blocked = blocked
        self.title = title
        self.png_bytes = png_bytes
        self.screenshots = 0

    def monitor_size(self) -> tuple[int, int]:
        return (self.width, self.height)

    def blocked_reason(self) -> str | None:
        return self.blocked

    def foreground_window(self) -> WindowInfo:
        return WindowInfo(title=self.title, left=0, top=0, right=800, bottom=600)

    def screenshot(self) -> Screenshot:
        self.screenshots += 1
        return Screenshot(self.width, self.height, self.png_bytes, encode_data_url(self.png_bytes))


class RecordingBackend:
    def __init__(self):
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.fail: str | None = None

    def _record(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.calls.append((name, args, kwargs))
        if self.fail == name:
            raise RuntimeError("backend boom")

    def move(self, x: int, y: int) -> None:
        self._record("move", x, y)

    def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> None:
        self._record("click", x, y, button=button, clicks=clicks)

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.3) -> None:
        self._record("drag", x1, y1, x2, y2, duration=duration)

    def scroll(self, amount: int, x: int | None = None, y: int | None = None) -> None:
        self._record("scroll", amount, x=x, y=y)

    def type_text(self, text: str) -> None:
        self._record("type_text", text)

    def press_key(self, key: str) -> None:
        self._record("press_key", key)

    def hotkey(self, keys: list[str]) -> None:
        self._record("hotkey", keys)

    def open_app(self, app: str) -> None:
        self._record("open_app", app)

    def wait(self, seconds: float) -> None:
        self._record("wait", seconds)


def make_turn(content: str = "", calls: list[tuple[str, dict[str, Any]]] | None = None) -> AssistantTurn:
    calls = calls or []
    raw_calls: list[dict[str, Any]] = []
    tool_calls: list[ToolCall] = []
    for index, (name, arguments) in enumerate(calls):
        call_id = f"call_{index + 1}"
        arguments_text = json.dumps(arguments, ensure_ascii=False)
        raw_calls.append(
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": arguments_text},
            }
        )
        tool_calls.append(ToolCall(call_id, name, arguments, arguments_text))
    raw_message: dict[str, Any] = {"role": "assistant", "content": content}
    if raw_calls:
        raw_message["tool_calls"] = raw_calls
    return AssistantTurn(content=content, tool_calls=tool_calls, raw_message=raw_message)


class ScriptedToolClient:
    def __init__(self, turns: list[Any]):
        self.turns = list(turns)
        self.messages_log: list[list[dict[str, Any]]] = []
        self.tools_log: list[list[dict[str, Any]]] = []
        self.asr_calls: list[bytes] = []
        self.tts_calls: list[str] = []
        self.asr_text = "你好"
        self.tts_bytes = b"RIFFaudio"
        self.tts_error: Exception | None = None
        self.has_api_key = True
        self.chat_started = threading.Event()

    def asr(self, wav_bytes: bytes) -> str:
        self.asr_calls.append(wav_bytes)
        return self.asr_text

    def tts(self, text: str) -> bytes:
        self.tts_calls.append(text)
        if self.tts_error is not None:
            raise self.tts_error
        return self.tts_bytes

    def chat(self, messages: list[dict[str, Any]]) -> str:
        raise AssertionError("启用电脑操作时应使用 chat_with_tools")

    def chat_with_tools(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AssistantTurn:
        self.messages_log.append(copy.deepcopy(messages))
        self.tools_log.append(tools)
        self.chat_started.set()
        if not self.turns:
            raise AssertionError("脚本里的模型回合已用完")
        turn = self.turns.pop(0)
        if callable(turn):
            return turn(messages)
        return turn
