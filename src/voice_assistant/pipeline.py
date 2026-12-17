"""语音对话主链路：热键录音 → ASR → 对话 → TTS → 播放，带打断与代际隔离。"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .audio import Recording, RETRY_HINT, sound_path
from .config import MISSING_KEY_HINT, MISSING_KEY_MESSAGE
from .conversation import Conversation
from .deepseek import DeepSeekError
from .logging_setup import get_logger, redact
from .models import (
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECOGNIZING,
    STATE_RECORDING,
    STATE_SPEAKING,
    STATE_THINKING,
    HudUpdate,
)

logger = get_logger("pipeline")

SHORT_AUDIO_MESSAGE = "说话时间太短"
SHORT_AUDIO_HINT = "请按住热键把话说完再松开"
EMPTY_TRANSCRIPT_MESSAGE = "没有识别到语音"
EMPTY_TRANSCRIPT_HINT = "请再说一次"
EMPTY_ANSWER_MESSAGE = "没有收到回答"
EMPTY_ANSWER_HINT = "请稍后再试"
UNEXPECTED_MESSAGE = "处理失败，请稍后再试"


class Pipeline:
    def __init__(
        self,
        *,
        client: Any,
        recorder: Any,
        player: Any,
        conversation: Conversation | None = None,
        on_update: Callable[[HudUpdate], None] | None = None,
        start_sound_path: Path | None = None,
        end_sound_path: Path | None = None,
    ):
        self.client = client
        self.recorder = recorder
        self.player = player
        self.conversation = conversation or Conversation()
        self._on_update = on_update or (lambda update: None)
        self._start_sound = start_sound_path or sound_path("voice-start.wav")
        self._end_sound = end_sound_path or sound_path("voice-end.wav")
        self._lock = threading.RLock()
        self._generation = 0
        self._recording = False
        self._recording_gen = 0
        self._cancel = threading.Event()
        self._worker: threading.Thread | None = None
        self._closed = False

    def initial_update(self) -> HudUpdate:
        if not getattr(self.client, "has_api_key", True):
            return HudUpdate(state=STATE_ERROR, message=MISSING_KEY_MESSAGE, hint=MISSING_KEY_HINT)
        return HudUpdate(state=STATE_IDLE)

    def on_hotkey_press(self) -> None:
        with self._lock:
            if self._closed or self._recording:
                return
            self._generation += 1
            gen = self._generation
            self._cancel.set()
            self._cancel = threading.Event()
            self._recording = True
            self._recording_gen = gen
            self._deliver_locked(HudUpdate(state=STATE_RECORDING))
            self._play_effect(gen, self._start_sound)
            try:
                self.recorder.start()
            except Exception as exc:
                self._recording = False
                self._deliver_locked(self._error_update(exc))

    def on_hotkey_release(self) -> None:
        with self._lock:
            if self._closed or not self._recording:
                return
            self._recording = False
            gen = self._recording_gen
            try:
                recording: Recording = self.recorder.stop()
            except Exception as exc:
                self._deliver_locked(self._error_update(exc))
                return
            self._play_effect(gen, self._end_sound)
            if not recording.is_usable:
                self._deliver_locked(
                    HudUpdate(state=STATE_ERROR, message=SHORT_AUDIO_MESSAGE, hint=SHORT_AUDIO_HINT)
                )
                return
            worker = threading.Thread(
                target=self._run_turn,
                args=(gen, recording),
                daemon=True,
                name="voice-turn",
            )
            self._worker = worker
            worker.start()

    def wait_for_idle(self, timeout: float = 5.0) -> bool:
        deadline = timeout
        while True:
            with self._lock:
                worker = self._worker
            if worker is None or not worker.is_alive():
                return True
            if deadline <= 0:
                return False
            worker.join(deadline)
            deadline = 0.0
            with self._lock:
                worker = self._worker
            if worker is None or not worker.is_alive():
                return True

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            self._generation += 1
            self._cancel.set()
            if self._recording:
                self._recording = False
                try:
                    self.recorder.stop()
                except Exception:
                    pass

    def _play_effect(self, gen: int, path: Path) -> None:
        try:
            self.player.play_effect(path)
        except Exception as exc:
            logger.warning("播放音效失败：%s", redact(str(exc)))

    def _deliver_locked(self, update: HudUpdate) -> None:
        if self._closed:
            return
        try:
            self._on_update(update)
        except Exception:
            logger.exception("HUD 更新回调失败")

    def _emit_current(self, gen: int, update: HudUpdate) -> bool:
        with self._lock:
            if self._closed or gen != self._generation:
                return False
            self._deliver_locked(update)
            return True

    def _is_current(self, gen: int) -> bool:
        with self._lock:
            return not self._closed and gen == self._generation

    def _current_cancel(self, gen: int) -> threading.Event | None:
        with self._lock:
            if self._closed or gen != self._generation:
                return None
            return self._cancel

    def _commit_turn(self, gen: int, text: str, answer: str) -> bool:
        with self._lock:
            if self._closed or gen != self._generation:
                return False
            self.conversation.add_turn(text, answer)
            return True

    def _error_update(self, exc: Exception) -> HudUpdate:
        if isinstance(exc, DeepSeekError):
            return HudUpdate(
                state=STATE_ERROR,
                message=redact(exc.user_message),
                hint=redact(exc.hint),
            )
        if isinstance(exc, Exception) and hasattr(exc, "user_message"):
            return HudUpdate(
                state=STATE_ERROR,
                message=redact(str(getattr(exc, "user_message"))),
                hint=redact(str(getattr(exc, "hint", RETRY_HINT))),
            )
        return HudUpdate(
            state=STATE_ERROR,
            message=redact(str(exc) or UNEXPECTED_MESSAGE),
            hint=RETRY_HINT,
        )

    def _run_turn(self, gen: int, recording: Recording) -> None:
        try:
            if not self._emit_current(gen, HudUpdate(state=STATE_RECOGNIZING)):
                return
            text = str(self.client.asr(recording.wav_bytes) or "").strip()
            if not self._is_current(gen):
                return
            if not text:
                self._emit_current(
                    gen,
                    HudUpdate(
                        state=STATE_ERROR,
                        message=EMPTY_TRANSCRIPT_MESSAGE,
                        hint=EMPTY_TRANSCRIPT_HINT,
                    ),
                )
                return
            if not self._emit_current(gen, HudUpdate(state=STATE_THINKING, transcript=text)):
                return
            messages = self.conversation.messages_for(text)
            answer = str(self.client.chat(messages) or "").strip()
            if not self._is_current(gen):
                return
            if not answer:
                self._emit_current(
                    gen,
                    HudUpdate(
                        state=STATE_ERROR,
                        transcript=text,
                        message=EMPTY_ANSWER_MESSAGE,
                        hint=EMPTY_ANSWER_HINT,
                    ),
                )
                return
            if not self._commit_turn(gen, text, answer):
                return
            if not self._emit_current(
                gen,
                HudUpdate(state=STATE_SPEAKING, transcript=text, answer=answer),
            ):
                return
            audio = self.client.tts(answer)
            cancel = self._current_cancel(gen)
            if cancel is None:
                return
            completed = bool(self.player.play_wav(audio, cancel))
            if not completed or not self._is_current(gen):
                return
            self._emit_current(gen, HudUpdate(state=STATE_IDLE))
        except Exception as exc:
            if isinstance(exc, DeepSeekError):
                logger.warning("对话失败：%s", redact(exc.user_message))
            else:
                logger.exception("对话处理异常")
            self._emit_current(gen, self._error_update(exc))
