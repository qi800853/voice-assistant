import logging

import httpx
import pytest

from tests.helpers import FakeClient, make_pipeline
from voice_assistant.config import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_VOICE,
    MISSING_KEY_HINT,
    MISSING_KEY_MESSAGE,
    load_settings,
)
from voice_assistant.deepseek import DeepSeekClient, DeepSeekError
from voice_assistant.logging_setup import RedactingFormatter, redact, register_secret
from voice_assistant.models import STATE_ERROR, STATE_IDLE


def test_load_settings_defaults_and_missing_key():
    settings = load_settings({"DEEPSEEK_API_KEY": "  "}, load_env_file=False)
    assert settings.api_key is None
    assert settings.has_api_key is False
    assert settings.base_url == DEFAULT_BASE_URL
    assert settings.model == DEFAULT_MODEL
    assert settings.voice_id == DEFAULT_VOICE


def test_load_settings_custom_values():
    settings = load_settings(
        {
            "DEEPSEEK_API_KEY": " sk-custom-key-123456 ",
            "DEEPSEEK_BASE_URL": "https://example.test/",
            "DEEPSEEK_MODEL": "deepseek-flash",
            "DEEPSEEK_TTS_VOICE": "tide",
        },
        load_env_file=False,
    )
    assert settings.api_key == "sk-custom-key-123456"
    assert settings.base_url == "https://example.test"
    assert settings.voice_id == "tide"


def test_redact_hides_registered_and_pattern_secrets():
    register_secret("custom-secret-value-42")
    text = "Authorization: Bearer sk-abcdefgh12345678 custom-secret-value-42"
    out = redact(text)
    assert "sk-abcdefgh12345678" not in out
    assert "custom-secret-value-42" not in out


def test_redacting_formatter_scrubs_arguments():
    secret = "sk-logsecret123456"
    register_secret(secret)
    record = logging.LogRecord("voice_assistant.test", logging.WARNING, __file__, 1, "failed key=%s", (secret,), None)
    formatted = RedactingFormatter("%(message)s").format(record)
    assert secret not in formatted
    assert "***" in formatted


@pytest.mark.parametrize("method", ["asr", "chat", "tts"])
def test_missing_key_raises_clear_error_without_network(method):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    client = DeepSeekClient(None, transport=httpx.MockTransport(handler))
    with pytest.raises(DeepSeekError) as exc_info:
        if method == "asr":
            client.asr(b"wav")
        elif method == "chat":
            client.chat([{"role": "user", "content": "hi"}])
        else:
            client.tts("hi")
    assert exc_info.value.user_message == MISSING_KEY_MESSAGE
    assert "DEEPSEEK_API_KEY" in exc_info.value.hint
    assert calls == []


def test_pipeline_initial_update_reports_missing_key():
    pipeline, _ = make_pipeline(client=FakeClient(has_api_key=False))
    update = pipeline.initial_update()
    assert update.state == STATE_ERROR
    assert update.message == MISSING_KEY_MESSAGE
    assert update.hint == MISSING_KEY_HINT


def test_pipeline_initial_update_idle_when_key_present():
    pipeline, _ = make_pipeline(client=FakeClient(has_api_key=True))
    assert pipeline.initial_update().state == STATE_IDLE
