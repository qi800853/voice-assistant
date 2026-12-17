"""本机配置：环境变量 > 用户配置(DPAPI) > 仓库 .env，密钥不落明文磁盘。"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from .dpapi import DpapiError, protect_text, unprotect_text
from .hotkey_config import DEFAULT_HOTKEY, HotkeyConfigError, normalize_hotkey
from .logging_setup import get_logger

logger = get_logger("config")

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"
DEFAULT_VOICE = "stella"
DEFAULT_EFFECT_VOLUME = 60
VOICE_OPTIONS = ("stella", "tide")
MISSING_KEY_MESSAGE = "未配置 DeepSeek API Key"
MISSING_KEY_HINT = "在托盘「设置」中填入 API Key，或设置环境变量 DEEPSEEK_API_KEY"
CONFIG_FILENAME = "config.json"
CONFIG_DIR_ENV = "VOICE_ASSISTANT_CONFIG_DIR"


class ConfigError(Exception):
    def __init__(self, user_message: str, hint: str = ""):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def resource_root() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass)
    return project_root()


def resolve_config_dir(config_dir: str | Path | None = None) -> Path:
    if config_dir is not None:
        return Path(config_dir)
    env_dir = (os.environ.get(CONFIG_DIR_ENV) or "").strip()
    if env_dir:
        return Path(env_dir)
    appdata = (os.environ.get("APPDATA") or "").strip()
    if appdata:
        return Path(appdata) / "VoiceAssistant"
    return Path.home() / ".config" / "voice-assistant"


def user_config_path(config_dir: str | Path | None = None) -> Path:
    return resolve_config_dir(config_dir) / CONFIG_FILENAME


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    voice_id: str = DEFAULT_VOICE
    effect_volume: int = DEFAULT_EFFECT_VOLUME
    hotkey: str = DEFAULT_HOTKEY
    api_key_source: str | None = None

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class UserConfig:
    api_key: str | None = None
    voice_id: str = DEFAULT_VOICE
    effect_volume: int = DEFAULT_EFFECT_VOLUME
    hotkey: str = DEFAULT_HOTKEY


def _clean(value: object) -> str:
    return str(value or "").strip()


def _clamp_volume(value: object) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return DEFAULT_EFFECT_VOLUME


def load_user_config(config_dir: str | Path | None = None) -> UserConfig:
    path = user_config_path(config_dir)
    if not path.is_file():
        return UserConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("读取用户配置失败，使用默认值：%s", exc)
        return UserConfig()
    if not isinstance(data, dict):
        return UserConfig()
    api_key: str | None = None
    encrypted = data.get("api_key_enc")
    if isinstance(encrypted, str) and encrypted.strip():
        try:
            api_key = unprotect_text(encrypted.strip()) or None
        except Exception as exc:
            logger.warning("解密已保存的 API Key 失败，按未配置处理：%s", exc)
    voice_id = _clean(data.get("voice_id")) or DEFAULT_VOICE
    if voice_id not in VOICE_OPTIONS:
        logger.warning("无效的音色配置 %s，回退默认 %s", voice_id, DEFAULT_VOICE)
        voice_id = DEFAULT_VOICE
    effect_volume = _clamp_volume(data.get("effect_volume", DEFAULT_EFFECT_VOLUME))
    hotkey_raw = _clean(data.get("hotkey")) or DEFAULT_HOTKEY
    try:
        hotkey = normalize_hotkey(hotkey_raw)
    except HotkeyConfigError as exc:
        logger.warning("无效的热键配置 %s，回退默认 %s：%s", hotkey_raw, DEFAULT_HOTKEY, exc)
        hotkey = DEFAULT_HOTKEY
    return UserConfig(
        api_key=api_key,
        voice_id=voice_id,
        effect_volume=effect_volume,
        hotkey=hotkey,
    )


def _existing_encrypted_key(path: Path) -> str | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and isinstance(data.get("api_key_enc"), str) and data["api_key_enc"].strip():
        return data["api_key_enc"].strip()
    return None


def save_user_config(config: UserConfig, config_dir: str | Path | None = None) -> Path:
    directory = resolve_config_dir(config_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ConfigError("无法创建配置目录，请检查用户目录权限") from exc
    path = directory / CONFIG_FILENAME
    hotkey = normalize_hotkey(config.hotkey)
    voice_id = _clean(config.voice_id) or DEFAULT_VOICE
    if voice_id not in VOICE_OPTIONS:
        raise ConfigError(f"不支持的音色：{voice_id}")
    payload: dict[str, object] = {
        "voice_id": voice_id,
        "effect_volume": _clamp_volume(config.effect_volume),
        "hotkey": hotkey,
    }
    api_key = _clean(config.api_key)
    if api_key:
        payload["api_key_enc"] = protect_text(api_key)
    else:
        kept = _existing_encrypted_key(path)
        if kept:
            payload["api_key_enc"] = kept
    temp = directory / (CONFIG_FILENAME + ".tmp")
    try:
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)
    except OSError as exc:
        raise ConfigError("无法保存设置文件，请检查用户目录权限") from exc
    return path


def _env_file_candidates() -> list[Path]:
    candidates = [Path.cwd() / ".env"]
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / ".env")
    else:
        candidates.append(project_root() / ".env")
    return candidates


def _read_env_file() -> dict[str, str]:
    for candidate in _env_file_candidates():
        if candidate.is_file():
            values = dotenv_values(candidate)
            return {key: str(value) for key, value in values.items() if value is not None}
    return {}


def load_settings(
    env: Mapping[str, str] | None = None,
    *,
    load_env_file: bool = True,
    config_dir: str | Path | None = None,
) -> Settings:
    if env is not None:
        api_key = _clean(env.get("DEEPSEEK_API_KEY")) or None
        base_url = _clean(env.get("DEEPSEEK_BASE_URL")) or DEFAULT_BASE_URL
        model = _clean(env.get("DEEPSEEK_MODEL")) or DEFAULT_MODEL
        voice = _clean(env.get("DEEPSEEK_TTS_VOICE")) or DEFAULT_VOICE
        return Settings(
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            model=model,
            voice_id=voice,
            api_key_source="env" if api_key else None,
        )
    process_env = os.environ
    dotenv_values_map = _read_env_file() if load_env_file else {}
    config_file_present = user_config_path(config_dir).is_file()
    user_config = load_user_config(config_dir)
    env_key = _clean(process_env.get("DEEPSEEK_API_KEY")) or None
    file_key = _clean(dotenv_values_map.get("DEEPSEEK_API_KEY")) or None
    if env_key:
        api_key, source = env_key, "env"
    elif user_config.api_key:
        api_key, source = user_config.api_key, "config"
    elif file_key:
        api_key, source = file_key, "env_file"
    else:
        api_key, source = None, None
    base_url = (
        _clean(process_env.get("DEEPSEEK_BASE_URL"))
        or _clean(dotenv_values_map.get("DEEPSEEK_BASE_URL"))
        or DEFAULT_BASE_URL
    )
    model = (
        _clean(process_env.get("DEEPSEEK_MODEL"))
        or _clean(dotenv_values_map.get("DEEPSEEK_MODEL"))
        or DEFAULT_MODEL
    )
    voice = (
        _clean(process_env.get("DEEPSEEK_TTS_VOICE"))
        or (user_config.voice_id if config_file_present else None)
        or _clean(dotenv_values_map.get("DEEPSEEK_TTS_VOICE"))
        or DEFAULT_VOICE
    )
    return Settings(
        api_key=api_key,
        base_url=base_url.rstrip("/"),
        model=model,
        voice_id=voice,
        effect_volume=user_config.effect_volume,
        hotkey=user_config.hotkey,
        api_key_source=source,
    )
