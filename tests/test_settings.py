import json
import sys
import uuid
from pathlib import Path

import httpx
import pytest

from tests.helpers import make_pcm
from voice_assistant.audio import AudioPlayer, analyze_pcm, apply_wav_volume, decode_wav, encode_wav
from voice_assistant.autostart import AutostartError, AutostartManager, default_launch_command
from voice_assistant.config import (
    ConfigError,
    UserConfig,
    load_settings,
    load_user_config,
    resolve_config_dir,
    save_user_config,
    user_config_path,
)
from voice_assistant.deepseek import DeepSeekClient, DeepSeekError
from voice_assistant.dpapi import DpapiError, protect_bytes, protect_text, unprotect_bytes, unprotect_text
from voice_assistant.hotkey import GlobalHotkey, HotkeyTracker, _keyboard_name
from voice_assistant.hotkey_config import (
    HotkeyConfigError,
    combo_keys,
    format_hotkey,
    normalize_hotkey,
    parse_hotkey,
)
from voice_assistant.single_instance import SingleInstance

WINDOWS_ONLY = pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows only")


@WINDOWS_ONLY
def test_dpapi_roundtrip_and_errors():
    text = "sk-dpapi-roundtrip-中文-123456"
    token = protect_text(text)
    assert token and text not in token
    assert unprotect_text(token) == text
    raw = protect_bytes(b"hello")
    assert unprotect_bytes(raw) == b"hello"
    with pytest.raises(DpapiError):
        unprotect_text("not-valid-base64!!")
    with pytest.raises(DpapiError):
        unprotect_text("YWJjZGVm")  # 合法 base64 但不是 DPAPI 密文


def test_save_and_load_user_config_with_encrypted_key(tmp_path):
    config_dir = tmp_path / "cfg"
    path = save_user_config(
        UserConfig(
            api_key="sk-config-secret-123456",
            voice_id="tide",
            effect_volume=50,
            hotkey="Ctrl + Alt + Space",
        ),
        config_dir=config_dir,
    )
    assert path == user_config_path(config_dir)
    raw = path.read_text(encoding="utf-8")
    assert "sk-config-secret-123456" not in raw
    payload = json.loads(raw)
    assert payload["voice_id"] == "tide"
    assert payload["effect_volume"] == 50
    assert payload["hotkey"] == "ctrl+alt+space"
    assert payload["api_key_enc"]
    loaded = load_user_config(config_dir)
    assert loaded.api_key == "sk-config-secret-123456"
    assert loaded.voice_id == "tide"
    assert loaded.effect_volume == 50
    assert loaded.hotkey == "ctrl+alt+space"


def test_save_without_new_key_preserves_existing_encrypted_key(tmp_path):
    config_dir = tmp_path / "cfg"
    save_user_config(UserConfig(api_key="sk-keep-me-123456", effect_volume=60), config_dir=config_dir)
    save_user_config(UserConfig(api_key=None, voice_id="tide", effect_volume=30, hotkey="ctrl+shift+f"), config_dir=config_dir)
    loaded = load_user_config(config_dir)
    assert loaded.api_key == "sk-keep-me-123456"
    assert loaded.voice_id == "tide"
    assert loaded.effect_volume == 30
    assert loaded.hotkey == "ctrl+shift+f"


def test_corrupt_or_invalid_config_degrades_without_crashing(tmp_path, caplog):
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    path = config_dir / "config.json"
    path.write_text("{broken json", encoding="utf-8")
    assert load_user_config(config_dir) == UserConfig()

    path.write_text(
        json.dumps(
            {
                "api_key_enc": "not-a-valid-cipher",
                "voice_id": "unknown",
                "effect_volume": 999,
                "hotkey": "ctrl+shift+esc",
            }
        ),
        encoding="utf-8",
    )
    loaded = load_user_config(config_dir)
    assert loaded.api_key is None
    assert loaded.voice_id == "stella"
    assert loaded.effect_volume == 100
    assert loaded.hotkey == "ctrl+shift+space"


def test_save_validates_voice_and_hotkey(tmp_path):
    config_dir = tmp_path / "cfg"
    with pytest.raises(ConfigError):
        save_user_config(UserConfig(voice_id="bad-voice"), config_dir=config_dir)
    with pytest.raises(HotkeyConfigError):
        save_user_config(UserConfig(hotkey="ctrl"), config_dir=config_dir)
    assert not (config_dir / "config.json").exists()


def test_config_dir_resolution_prefers_arg_then_env(monkeypatch, tmp_path):
    env_dir = tmp_path / "env_cfg"
    monkeypatch.setenv("VOICE_ASSISTANT_CONFIG_DIR", str(env_dir))
    assert resolve_config_dir() == env_dir
    assert resolve_config_dir(tmp_path / "arg") == tmp_path / "arg"


def test_settings_precedence_env_over_config_over_dotenv(monkeypatch, tmp_path):
    for name in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL", "DEEPSEEK_TTS_VOICE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "DEEPSEEK_API_KEY=sk-dotenv-key-111111\nDEEPSEEK_TTS_VOICE=tide\nDEEPSEEK_MODEL=deepseek-flash\n",
        encoding="utf-8",
    )
    config_dir = tmp_path / "cfg"
    save_user_config(
        UserConfig(api_key="sk-config-key-222222", voice_id="stella", effect_volume=50, hotkey="ctrl+alt+space"),
        config_dir=config_dir,
    )
    monkeypatch.setenv("VOICE_ASSISTANT_CONFIG_DIR", str(config_dir))

    from_config = load_settings()
    assert from_config.api_key == "sk-config-key-222222"
    assert from_config.api_key_source == "config"
    assert from_config.voice_id == "stella"
    assert from_config.effect_volume == 50
    assert from_config.hotkey == "ctrl+alt+space"

    monkeypatch.setenv("DEEPSEEK_API_KEY", "  sk-env-key-333333  ")
    monkeypatch.setenv("DEEPSEEK_TTS_VOICE", "tide")
    from_env = load_settings()
    assert from_env.api_key == "sk-env-key-333333"
    assert from_env.api_key_source == "env"
    assert from_env.voice_id == "tide"

    monkeypatch.delenv("DEEPSEEK_API_KEY")
    monkeypatch.delenv("DEEPSEEK_TTS_VOICE")
    from_dotenv = load_settings(config_dir=tmp_path / "empty_cfg")
    assert from_dotenv.api_key == "sk-dotenv-key-111111"
    assert from_dotenv.api_key_source == "env_file"
    assert from_dotenv.voice_id == "tide"
    import os

    assert os.environ.get("DEEPSEEK_API_KEY") is None


@pytest.mark.parametrize(
    ("raw", "canonical", "display"),
    [
        ("Ctrl + Shift + Space", "ctrl+shift+space", "Ctrl + Shift + Space"),
        ("shift+ctrl+alt+F", "ctrl+alt+shift+f", "Ctrl + Alt + Shift + F"),
        ("Ctrl+Alt+Space", "ctrl+alt+space", "Ctrl + Alt + Space"),
        ("Alt+Shift+5", "alt+shift+5", "Alt + Shift + 5"),
        ("Ctrl+F12", "ctrl+f12", "Ctrl + F12"),
        ("Ctrl+shift+enter", "ctrl+shift+enter", "Ctrl + Shift + Enter"),
    ],
)
def test_hotkey_normalize_and_format(raw, canonical, display):
    assert normalize_hotkey(raw) == canonical
    assert format_hotkey(canonical) == display
    modifiers, key = parse_hotkey(raw)
    assert key in combo_keys(canonical)
    assert modifiers <= combo_keys(canonical)


@pytest.mark.parametrize(
    "bad",
    ["", "   ", "ctrl", "ctrl+shift", "shift", "ctrl+shift+esc", "ctrl+a+b", "space", "ctrl+shift+盘", "hyper+space"],
)
def test_hotkey_rejects_invalid_combinations(bad):
    with pytest.raises(HotkeyConfigError):
        normalize_hotkey(bad)


def test_hotkey_tracker_with_custom_combo():
    events = []
    tracker = HotkeyTracker(lambda: events.append("press"), lambda: events.append("release"), "ctrl+alt+space")
    tracker.key_down("shift")
    tracker.key_down("ctrl")
    tracker.key_down("alt")
    assert events == []
    tracker.key_down("space")
    tracker.key_down("space")
    assert events == ["press"]
    tracker.key_up("alt")
    assert events == ["press", "release"]
    tracker.key_down("alt")
    assert events == ["press", "release", "press"]
    tracker.reset(notify=True)
    assert events == ["press", "release", "press", "release"]


def test_global_hotkey_can_switch_combo_without_real_listener(monkeypatch):
    hotkey = GlobalHotkey(lambda: None, lambda: None, hotkey="ctrl+alt+space")
    assert hotkey.hotkey == "ctrl+alt+space"
    started = []
    monkeypatch.setattr(hotkey, "start", lambda: started.append(hotkey.hotkey))
    hotkey.set_hotkey("Ctrl+Shift+F")
    assert hotkey.hotkey == "ctrl+shift+f"
    assert started == ["ctrl+shift+f"]


def test_keyboard_name_supports_configured_keys():
    from pynput import keyboard

    assert _keyboard_name(keyboard.KeyCode.from_char("f"), keyboard) == "f"
    assert _keyboard_name(keyboard.KeyCode.from_char("7"), keyboard) == "7"
    assert _keyboard_name(keyboard.Key.f5, keyboard) == "f5"
    assert _keyboard_name(keyboard.Key.alt_l, keyboard) == "alt"
    assert _keyboard_name(keyboard.Key.enter, keyboard) == "enter"


@WINDOWS_ONLY
def test_single_instance_mutex_blocks_second_and_releases():
    name = f"Local\\VoiceAssistantTest-{uuid.uuid4().hex}"
    first = SingleInstance(name)
    second = SingleInstance(name)
    assert first.acquire() is True
    assert first.acquire() is True
    try:
        assert second.acquire() is False
        assert second.held is False
    finally:
        first.release()
    assert first.held is False
    third = SingleInstance(name)
    try:
        assert third.acquire() is True
    finally:
        third.release()


class FakeRegistry:
    def __init__(self):
        self.values: dict[str, str] = {}
        self.fail = False

    def get(self, name):
        if self.fail:
            raise OSError("registry boom")
        return self.values.get(name)

    def set(self, name, value):
        if self.fail:
            raise OSError("registry boom")
        self.values[name] = value

    def delete(self, name):
        if self.fail:
            raise OSError("registry boom")
        self.values.pop(name, None)


def test_autostart_manager_enable_disable_and_failure():
    registry = FakeRegistry()
    manager = AutostartManager(command='"C:\\Apps\\VoiceAssistant.exe"', registry=registry, value_name="VoiceAssistantTest")
    assert manager.is_enabled() is False
    manager.set_enabled(True)
    assert registry.values["VoiceAssistantTest"] == '"C:\\Apps\\VoiceAssistant.exe"'
    assert manager.is_enabled() is True
    manager.set_enabled(False)
    assert "VoiceAssistantTest" not in registry.values
    assert manager.is_enabled() is False
    manager.set_enabled(False)
    registry.fail = True
    assert manager.is_enabled() is False
    with pytest.raises(AutostartError) as exc_info:
        manager.set_enabled(True)
    assert "注册表权限" in exc_info.value.user_message


def test_default_launch_command_frozen_and_dev():
    assert default_launch_command(executable="C:\\Apps\\VoiceAssistant.exe", frozen=True) == '"C:\\Apps\\VoiceAssistant.exe"'
    exists = lambda path: path.name == "pythonw.exe"
    assert (
        default_launch_command(executable="C:\\Python312\\python.exe", frozen=False, pythonw_exists=exists)
        == '"C:\\Python312\\pythonw.exe" -m voice_assistant'
    )
    assert (
        default_launch_command(executable="C:\\Python312\\python.exe", frozen=False, pythonw_exists=lambda path: False)
        == '"C:\\Python312\\python.exe" -m voice_assistant'
    )


@pytest.mark.parametrize(
    ("status", "expected_message", "hint_contains"),
    [
        (401, "API Key 无效或已过期", "设置"),
        (402, "余额不足", "充值"),
        (403, "没有权限", "权限"),
        (404, "接口地址不正确", "DEEPSEEK_BASE_URL"),
        (500, "服务暂时不可用", "Ctrl+Shift+Space"),
    ],
)
def test_deepseek_error_prompts_are_actionable(status, expected_message, hint_contains):
    client = DeepSeekClient(
        "sk-m3-error-test-123456",
        transport=httpx.MockTransport(lambda request: httpx.Response(status, json={"error": {"message": "x"}})),
        retry_delay=0,
        sleep=lambda s: None,
    )
    with pytest.raises(DeepSeekError) as exc_info:
        client.asr(b"wav")
    error = exc_info.value
    assert expected_message in error.user_message
    assert hint_contains in error.hint
    assert error.status_code == status


def test_deepseek_client_setters_for_live_apply():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.read())
        return httpx.Response(200, content=b"audio")

    client = DeepSeekClient("sk-old-key-123456", transport=httpx.MockTransport(handler), retry_delay=0, sleep=lambda s: None)
    assert client.voice_id == "stella"
    client.set_api_key("sk-new-key-654321")
    client.set_voice_id("tide")
    assert client.has_api_key is True
    assert client.voice_id == "tide"
    assert client.tts("你好") == b"audio"
    assert seen["auth"] == "Bearer sk-new-key-654321"
    assert seen["body"]["voice_id"] == "tide"
    client.set_voice_id("   ")
    assert client.voice_id == "tide"


def test_effect_volume_scaling_and_player_settings():
    base = encode_wav(make_pcm(0.2, 1000))
    assert decode_wav(base)
    half = apply_wav_volume(base, 50)
    _, rms_half = analyze_pcm(decode_wav(half)[2])
    _, rms_full = analyze_pcm(decode_wav(apply_wav_volume(base, 100))[2])
    _, rms_zero = analyze_pcm(decode_wav(apply_wav_volume(base, 0))[2])
    _, rms_over = analyze_pcm(decode_wav(apply_wav_volume(base, 150))[2])
    _, rms_neg = analyze_pcm(decode_wav(apply_wav_volume(base, -5))[2])
    assert abs(rms_half - 500) <= 1
    assert abs(rms_full - 1000) <= 1
    assert rms_zero == 0 and rms_neg == 0
    assert abs(rms_over - 1000) <= 1
    player = AudioPlayer(effect_volume=50)
    assert player.effect_volume == 50
    player.set_effect_volume(150)
    assert player.effect_volume == 100
    player.set_effect_volume(-3)
    assert player.effect_volume == 0
    assert AudioPlayer().effect_volume == 60
