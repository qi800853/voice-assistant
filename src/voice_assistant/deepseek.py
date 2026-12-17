"""DeepSeek 官方 API 客户端：ASR、对话与 TTS。"""

from __future__ import annotations

import time
from collections.abc import Callable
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


def _status_message(action: str, status: int) -> str:
    if status == 400:
        return f"{action}请求无效，请重试"
    if status == 408:
        return "上传超时，请重试"
    if status == 413:
        return "录音过长，请缩短后重试"
    if status == 429:
        return "请求太频繁，请稍后重试"
    if status == 503:
        return "服务繁忙，请稍后重试"
    if status == 504:
        return "服务响应超时，请稍后重试"
    return f"{action}失败（HTTP {status}），请稍后重试"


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
                raise DeepSeekError(_status_message(action, response.status_code), status_code=response.status_code)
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

    def tts(self, text: str) -> bytes:
        payload = {"text": text, "voice_id": self._voice_id, "format": "wav"}
        response = self._request("POST", "/v1/tools/tts", "语音合成", json=payload)
        if not response.content:
            raise DeepSeekError("语音合成结果为空，请稍后再试")
        return response.content
