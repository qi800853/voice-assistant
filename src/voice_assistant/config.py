"""本机配置：从环境变量与 .env 读取，不把密钥写进仓库。"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"
DEFAULT_VOICE = "stella"
MISSING_KEY_MESSAGE = "未配置 DeepSeek API Key"
MISSING_KEY_HINT = "在项目根目录的 .env 中设置 DEEPSEEK_API_KEY 后重启助手"


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    voice_id: str = DEFAULT_VOICE

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key)


def load_settings(env: Mapping[str, str] | None = None, *, load_env_file: bool = True) -> Settings:
    if env is None:
        if load_env_file:
            for candidate in (Path.cwd() / ".env", project_root() / ".env"):
                if candidate.is_file():
                    load_dotenv(candidate, override=False)
                    break
        env = os.environ
    api_key = (env.get("DEEPSEEK_API_KEY") or "").strip() or None
    base_url = (env.get("DEEPSEEK_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    model = (env.get("DEEPSEEK_MODEL") or "").strip() or DEFAULT_MODEL
    voice = (env.get("DEEPSEEK_TTS_VOICE") or "").strip() or DEFAULT_VOICE
    return Settings(
        api_key=api_key,
        base_url=base_url.rstrip("/"),
        model=model,
        voice_id=voice,
    )
