"""DeepSeek 官方 API 客户端：ASR、对话与 TTS。"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from .config import DEFAULT_BASE_URL, DEFAULT_MODEL, DEFAULT_VOICE, MISSING_KEY_HINT, MISSING_KEY_MESSAGE
from .logging_setup import get_logger, register_secret

RETRYABLE_STATUS = {429, 503, 504}
DEFAULT_TIMEOUT = httpx.Timeout(120.0, connect=10.0)
RETRY_HINT = "再按住 Ctrl+Shift+Space 试一次"

logger = get_logger("deepseek")


class DeepSeekError(Exception):
    def __init__(self, user_message: str, hint: str = RETRY_HINT, status_code: int | None = None):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint
        self.status_code = status_code


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    raw_arguments: str = ""
    parse_error: str | None = None


@dataclass
class AssistantTurn:
    content: str
    tool_calls: list[ToolCall]
    raw_message: dict[str, Any]


def _status_message(action: str, status: int) -> str:
    if status == 400:
        return f"{action}请求无效，请重试"
    if status == 401:
        return "API Key 无效或已过期，请在托盘「设置」中检查"
    if status == 402:
        return "DeepSeek 账户余额不足，请充值后再试"
    if status == 403:
        return "没有权限使用该服务，请检查 DeepSeek 账号权限"
    if status == 404:
        return "接口地址不正确，请检查 DEEPSEEK_BASE_URL"
    if status == 408:
        return "上传超时，请重试"
    if status == 413:
        return "录音过长，请缩短后重试"
    if status == 429:
        return "请求太频繁，请稍后重试"
    if status == 500:
        return "服务暂时不可用，请稍后重试"
    if status == 503:
        return "服务繁忙，请稍后重试"
    if status == 504:
        return "服务响应超时，请稍后重试"
    return f"{action}失败（HTTP {status}），请稍后重试"


def _status_hint(status: int) -> str | None:
    if status == 401:
        return "右键托盘图标打开「设置」，检查或重新填写 DeepSeek API Key"
    if status == 402:
        return "在 DeepSeek 平台充值后再按住 Ctrl+Shift+Space 试一次"
    if status == 403:
        return "在 DeepSeek 平台确认账号权限后再试"
    if status == 404:
        return "检查 .env 或环境变量中的 DEEPSEEK_BASE_URL"
    return None


class DeepSeekClient:
    def __init__(
        self,
        api_key: str | None,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        voice_id: str = DEFAULT_VOICE,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: httpx.Timeout = DEFAULT_TIMEOUT,
        retry_delay: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._api_key = (api_key or "").strip()
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._voice_id = voice_id
        self._transport = transport
        self._timeout = timeout
        self._retry_delay = retry_delay
        self._sleep = sleep
        register_secret(self._api_key)

    @property
    def has_api_key(self) -> bool:
        return bool(self._api_key)

    @property
    def voice_id(self) -> str:
        return self._voice_id

    def set_api_key(self, api_key: str | None) -> None:
        self._api_key = (api_key or "").strip()
        register_secret(self._api_key)

    def set_voice_id(self, voice_id: str) -> None:
        cleaned = (voice_id or "").strip()
        if cleaned:
            self._voice_id = cleaned

    def _request(self, method: str, path: str, action: str, **kwargs: Any) -> httpx.Response:
        if not self._api_key:
            raise DeepSeekError(MISSING_KEY_MESSAGE, MISSING_KEY_HINT)
        url = f"{self._base_url}{path}"
        headers = {"Authorization": f"Bearer {self._api_key}"}
        for attempt in range(2):
            last_attempt = attempt == 1
            try:
                with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
                    response = client.request(method, url, headers=headers, **kwargs)
            except httpx.TimeoutException as exc:
                if not last_attempt:
                    self._sleep(self._retry_delay)
                    continue
                raise DeepSeekError("请求超时，请检查网络后重试") from exc
            except httpx.TransportError as exc:
                if not last_attempt:
                    self._sleep(self._retry_delay)
                    continue
                raise DeepSeekError("网络连接失败，请检查网络后重试") from exc
            if response.status_code in RETRYABLE_STATUS and not last_attempt:
                logger.warning("%s 返回 %s，重试一次", action, response.status_code)
                self._sleep(self._retry_delay)
                continue
            if response.status_code >= 400:
                logger.warning("%s 失败：HTTP %s", action, response.status_code)
                raise DeepSeekError(
                    _status_message(action, response.status_code),
                    hint=_status_hint(response.status_code) or RETRY_HINT,
                    status_code=response.status_code,
                )
            return response
        raise DeepSeekError(f"{action}失败，请稍后重试")

    def asr(self, wav_bytes: bytes) -> str:
        response = self._request(
            "POST",
            "/v1/tools/asr",
            "语音识别",
            files={"file": ("speech.wav", wav_bytes, "audio/wav")},
        )
        try:
            data = response.json()
        except ValueError as exc:
            raise DeepSeekError("语音识别返回异常，请稍后重试") from exc
        return str(data.get("text") or "").strip()

    def chat(self, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": self._model,
            "messages": messages,
            "thinking": {"type": "disabled"},
        }
        response = self._request("POST", "/chat/completions", "对话", json=payload)
        try:
            data = response.json()
            answer = data["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise DeepSeekError("对话返回异常，请稍后重试") from exc
        answer = str(answer).strip()
        if not answer:
            raise DeepSeekError("没有收到回答，请稍后再试")
        return answer

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AssistantTurn:
        payload = {
            "model": self._model,
            "messages": messages,
            "tools": tools,
            "thinking": {"type": "disabled"},
        }
        response = self._request("POST", "/chat/completions", "对话", json=payload)
        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise DeepSeekError("对话返回异常，请稍后重试") from exc
        content = str(message.get("content") or "").strip()
        raw_calls = message.get("tool_calls") or []
        tool_calls: list[ToolCall] = []
        for index, raw in enumerate(raw_calls):
            call_id = str(raw.get("id") or f"call_{index}") if isinstance(raw, dict) else f"call_{index}"
            if not isinstance(raw, dict):
                tool_calls.append(ToolCall(call_id, "", {}, "", "工具调用格式无效"))
                continue
            function = raw.get("function") or {}
            name = str(function.get("name") or "")
            raw_arguments = function.get("arguments")
            if isinstance(raw_arguments, dict):
                arguments = raw_arguments
                arguments_text = json.dumps(raw_arguments, ensure_ascii=False)
            else:
                arguments_text = str(raw_arguments or "{}")
                try:
                    parsed = json.loads(arguments_text or "{}")
                except json.JSONDecodeError as exc:
                    tool_calls.append(ToolCall(call_id, name, {}, arguments_text, f"参数不是合法 JSON：{exc.msg}"))
                    continue
                if not isinstance(parsed, dict):
                    tool_calls.append(ToolCall(call_id, name, {}, arguments_text, "参数必须是 JSON 对象"))
                    continue
                arguments = parsed
            tool_calls.append(ToolCall(call_id, name, arguments, arguments_text))
        raw_message: dict[str, Any] = {"role": "assistant", "content": message.get("content") or ""}
        if raw_calls:
            raw_message["tool_calls"] = raw_calls
        if not tool_calls and not content:
            raise DeepSeekError("没有收到回答，请稍后再试")
        return AssistantTurn(content=content, tool_calls=tool_calls, raw_message=raw_message)

    def tts(self, text: str) -> bytes:
        payload = {"text": text, "voice_id": self._voice_id, "format": "wav"}
        response = self._request("POST", "/v1/tools/tts", "语音合成", json=payload)
        if not response.content:
            raise DeepSeekError("语音合成结果为空，请稍后再试")
        return response.content
