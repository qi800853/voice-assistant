import json

import httpx
import pytest

from voice_assistant.deepseek import DeepSeekClient, DeepSeekError

API_KEY = "sk-edge-test-12345678"


def make_client(handler, **kwargs):
    return DeepSeekClient(
        API_KEY,
        transport=httpx.MockTransport(handler),
        retry_delay=0,
        sleep=lambda seconds: None,
        **kwargs,
    )


def test_timeout_is_retried_once_then_mapped():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ReadTimeout("slow", request=request)

    client = make_client(handler)
    with pytest.raises(DeepSeekError) as exc_info:
        client.tts("hi")
    assert calls["n"] == 2
    assert exc_info.value.user_message == "请求超时，请检查网络后重试"


@pytest.mark.parametrize(
    ("status", "method", "expected"),
    [
        (400, "asr", "语音识别请求无效，请重试"),
        (408, "asr", "上传超时，请重试"),
        (500, "chat", "对话失败（HTTP 500），请稍后重试"),
        (401, "tts", "语音合成失败（HTTP 401），请稍后重试"),
    ],
)
def test_status_mappings(status, method, expected):
    client = make_client(lambda request: httpx.Response(status, json={"error": {"message": "x"}}))
    with pytest.raises(DeepSeekError) as exc_info:
        if method == "asr":
            client.asr(b"wav")
        elif method == "chat":
            client.chat([{"role": "user", "content": "hi"}])
        else:
            client.tts("hi")
    assert exc_info.value.user_message == expected
    assert exc_info.value.status_code == status


def test_empty_or_malformed_payloads_are_readable():
    client = make_client(lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "   "}}]}))
    with pytest.raises(DeepSeekError) as exc_info:
        client.chat([{"role": "user", "content": "hi"}])
    assert exc_info.value.user_message == "没有收到回答，请稍后再试"

    client = make_client(lambda request: httpx.Response(200, content=b""))
    with pytest.raises(DeepSeekError) as exc_info:
        client.tts("hi")
    assert exc_info.value.user_message == "语音合成结果为空，请稍后再试"

    client = make_client(lambda request: httpx.Response(200, text="<html>bad</html>"))
    with pytest.raises(DeepSeekError) as exc_info:
        client.asr(b"wav")
    assert exc_info.value.user_message == "语音识别返回异常，请稍后重试"


def test_custom_base_url_and_voice_are_used():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.read())
        return httpx.Response(200, content=b"audio")

    client = make_client(handler, base_url="https://proxy.example.test/", voice_id="tide")
    assert client.tts("你好") == b"audio"
    assert seen["url"] == "https://proxy.example.test/v1/tools/tts"
    assert seen["body"]["voice_id"] == "tide"
