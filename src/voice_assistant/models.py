"""HUD 状态与更新事件。"""

from __future__ import annotations

from dataclasses import dataclass

STATE_IDLE = "idle"
STATE_RECORDING = "recording"
STATE_RECOGNIZING = "recognizing"
STATE_THINKING = "thinking"
STATE_ACTING = "acting"
STATE_SPEAKING = "speaking"
STATE_ERROR = "error"

ALL_STATES = (
    STATE_IDLE,
    STATE_RECORDING,
    STATE_RECOGNIZING,
    STATE_THINKING,
    STATE_ACTING,
    STATE_SPEAKING,
    STATE_ERROR,
)


@dataclass(frozen=True)
class HudUpdate:
    state: str = STATE_IDLE
    transcript: str = ""
    answer: str = ""
    message: str = ""
    hint: str = ""
    detail: str = ""
