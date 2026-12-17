import json

import httpx
import pytest

from voice_assistant.deepseek import DeepSeekClient, DeepSeekError

API_KEY = "sk-unit-test-12345678"


def make_client(handler, retry_delay: float = 0.5):
    sleeps: list[float] = []
    client = DeepSeekClient(
        API_KEY,
        transport=httpx.MockTransport(handler),
        retry_delay=retry_delay,
        sleep=sleeps.append,
    )
    return client, sleeps


def test_asr_posts_multipart_to_official_endpoint():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["content_type"] = request.headers.get("content-type", "")
        seen["body"] = request.read()
        return httpx.Response(200, json={"request_id": "r1", "text": "  你好世界  ", "duration_ms": 1200})

    client, _ = make_client(handler)
    text = client.asr(b"RIFF-wav-bytes")
    assert text == "你好世界"
    assert seen["method"] == "POST"
    assert seen["url"] == "https://api.deepseek.com/v1/tools/asr"
    assert seen["auth"] == f"Bearer {API_KEY}"
    assert "multipart/form-data" in seen["content_type"]
    assert b'name="file"' in seen["body"]
    assert b"RIFF-wav-bytes" in seen["body"]


def test_chat_uses_non_thinking_deepseek_flash():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.read())
        return httpx.Response(200, json={"choices": [{"message": {"content": "  好的  "}}]})

    client, _ = make_client(handler)
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "问"}]
    answer = client.chat(messages)
    assert answer == "好的"
    assert seen["url"] == "https://api.deepseek.com/chat/completions"
    assert seen["auth"] == f"Bearer {API_KEY}"
    assert seen["body"]["model"] == "deepseek-flash"
    assert seen["body"]["messages"] == messages
    assert seen["body"]["thinking"] == {"type": "disabled"}


def test_tts_posts_text_voice_and_format_and_returns_audio():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.read())
        return httpx.Response(200, content=b"RIFFaudio", headers={"content-type": "audio/wav"})

    client, _ = make_client(handler)
    audio = client.tts("你好")
    assert audio == b"RIFFaudio"
    assert seen["url"] == "https://api.deepseek.com/v1/tools/tts"
    assert seen["auth"] == f"Bearer {API_KEY}"
    assert seen["body"] == {"text": "你好", "voice_id": "stella", "format": "wav"}


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.asr(b"wav"),
        lambda c: c.chat([{"role": "user", "content": "hi"}]),
        lambda c: c.tts("hi"),
    ],
)
@pytest.mark.parametrize("first_status", [429, 503, 504])
def test_retryable_status_is_retried_once_then_succeeds(call, first_status):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(first_status, json={"error": {"message": "busy"}})
        if request.url.path.endswith("/asr"):
            return httpx.Response(200, json={"text": "ok"})
        if request.url.path.endswith("/chat/completions"):
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
        return httpx.Response(200, content=b"audio")

    client, sleeps = make_client(handler, retry_delay=0.25)
    assert call(client)
    assert calls["n"] == 2
    assert sleeps == [0.25]


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (503, "服务繁忙，请稍后重试"),
        (429, "请求太频繁，请稍后重试"),
        (504, "服务响应超时，请稍后重试"),
    ],
)
def test_retry_exhausted_raises_readable_error(status, expected):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(status, json={"error": {"message": "fail"}})

    client, sleeps = make_client(handler, retry_delay=0.25)
    with pytest.raises(DeepSeekError) as exc_info:
        client.asr(b"wav")
    assert calls["n"] == 2
    assert sleeps == [0.25]
    assert exc_info.value.status_code == status
    assert exc_info.value.user_message == expected


def test_non_retryable_status_message_and_single_call():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(413, json={"error": {"message": "too large"}})

    client, sleeps = make_client(handler)
    with pytest.raises(DeepSeekError) as exc_info:
        client.asr(b"wav")
    assert calls["n"] == 1
    assert sleeps == []
    assert exc_info.value.user_message == "录音过长，请缩短后重试"


def test_transport_error_is_retried_once_and_mapped():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ConnectError("boom", request=request)

    client, sleeps = make_client(handler)
    with pytest.raises(DeepSeekError) as exc_info:
        client.chat([{"role": "user", "content": "hi"}])
    assert calls["n"] == 2
    assert sleeps == [0.5]
    assert "网络连接失败" in exc_info.value.user_message


def test_unexpected_payload_maps_to_readable_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    client, _ = make_client(handler)
    with pytest.raises(DeepSeekError) as exc_info:
        client.chat([{"role": "user", "content": "hi"}])
    assert exc_info.value.user_message == "对话返回异常，请稍后重试"
