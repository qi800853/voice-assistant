"""语音对话与电脑操作主链路：热键录音 → ASR → 对话/工具调用 → TTS 播放。"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .audio import Recording, RETRY_HINT, sound_path
from .computer_agent import (
    COMPUTER_SYSTEM_PROMPT,
    COMPUTER_TOOLS,
    DEFAULT_MAX_STEPS,
    DEFAULT_TIMEOUT_SECONDS,
    AgentCancelled,
    ComputerAgent,
)
from .config import MISSING_KEY_HINT, MISSING_KEY_MESSAGE
from .conversation import Conversation
from .deepseek import DeepSeekError
from .logging_setup import get_logger, redact
from .models import (
    STATE_ACTING,
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECOGNIZING,
    STATE_RECORDING,
    STATE_SPEAKING,
    STATE_THINKING,
    HudUpdate,
)
from .safety import is_confirmation

logger = get_logger("pipeline")

SHORT_AUDIO_MESSAGE = "说话时间太短"
SHORT_AUDIO_HINT = "请按住热键把话说完再松开"
EMPTY_TRANSCRIPT_MESSAGE = "没有识别到语音"
EMPTY_TRANSCRIPT_HINT = "请再说一次"
EMPTY_ANSWER_MESSAGE = "没有收到回答"
EMPTY_ANSWER_HINT = "请稍后再试"
UNEXPECTED_MESSAGE = "处理失败，请稍后再试"

CANCEL_AFTER_CONFIRM_HINT = "已取消操作"
CONFIRM_PROMPT_TEMPLATE = "这个操作需要你确认：{summary}。请按住语音键说确认继续，说其他内容取消。"
CONFIRM_HUD_DETAIL = "需要确认：{summary}"
CONFIRM_HUD_HINT = "按住热键说「确认」继续，说其他内容取消"
CONFIRM_RECORD_HINT = "请说「确认」继续，说其他内容取消"
CONFIRM_RECOGNIZING = "正在识别确认…"
ACTING_HINT = "再按热键可打断"


class _PendingConfirmation:
    def __init__(self, generation: int, summary: str):
        self.generation = generation
        self.summary = summary
        self.decision: bool | None = None
        self.reason = "cancelled"
        self.done = threading.Event()
        self.prompt_stop = threading.Event()
        self.busy = False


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
        screen: Any = None,
        executor: Any = None,
        max_steps: int = DEFAULT_MAX_STEPS,
        agent_timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ):
        self.client = client
        self.recorder = recorder
        self.player = player
        self.screen = screen
        self.executor = executor
        self.conversation = conversation or Conversation()
        self._on_update = on_update or (lambda update: None)
        self._start_sound = start_sound_path or sound_path("voice-start.wav")
        self._end_sound = end_sound_path or sound_path("voice-end.wav")
        self._lock = threading.RLock()
        self._generation = 0
        self._recording = False
        self._recording_gen = 0
        self._confirm_recording = False
        self._pending: _PendingConfirmation | None = None
        self._cancel = threading.Event()
        self._workers: list[threading.Thread] = []
        self._closed = False
        self._computer_enabled = screen is not None and executor is not None
        self._max_steps = max_steps
        self._agent_timeout = agent_timeout

    def initial_update(self) -> HudUpdate:
        if not getattr(self.client, "has_api_key", True):
            return HudUpdate(state=STATE_ERROR, message=MISSING_KEY_MESSAGE, hint=MISSING_KEY_HINT)
        return HudUpdate(state=STATE_IDLE)

    def on_hotkey_press(self) -> None:
        with self._lock:
            if self._closed:
                return
            pending = self._pending
            if pending is not None and pending.generation == self._generation:
                if pending.busy or self._recording:
                    return
                pending.prompt_stop.set()
                pending.busy = True
                self._recording = True
                self._recording_gen = pending.generation
                self._confirm_recording = True
                self._deliver_locked(
                    HudUpdate(
                        state=STATE_ACTING,
                        detail=CONFIRM_RECORD_HINT,
                        hint="松开结束",
                    )
                )
                self._play_effect(pending.generation, self._start_sound)
                try:
                    self.recorder.start()
                except Exception as exc:
                    self._recording = False
                    self._confirm_recording = False
                    pending.busy = False
                    pending.decision = False
                    pending.reason = "mic_error"
                    pending.done.set()
                    self._deliver_locked(self._error_update(exc))
                return
            if self._recording:
                return
            self._generation += 1
            gen = self._generation
            self._cancel.set()
            self._cancel = threading.Event()
            if self._pending is not None:
                old = self._pending
                self._pending = None
                old.prompt_stop.set()
                old.decision = False
                old.done.set()
            self._recording = True
            self._recording_gen = gen
            self._confirm_recording = False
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
            pending = self._pending
            if self._confirm_recording and pending is not None:
                self._confirm_recording = False
                gen = self._recording_gen
                try:
                    recording: Recording = self.recorder.stop()
                except Exception as exc:
                    pending.busy = False
                    pending.decision = False
                    pending.reason = "error"
                    pending.done.set()
                    self._deliver_locked(self._error_update(exc))
                    return
                self._play_effect(gen, self._end_sound)
                if not recording.is_usable:
                    pending.busy = False
                    pending.decision = False
                    pending.done.set()
                    self._deliver_locked(
                        HudUpdate(state=STATE_ERROR, message=SHORT_AUDIO_MESSAGE, hint=CANCEL_AFTER_CONFIRM_HINT)
                    )
                    return
                self._deliver_locked(HudUpdate(state=STATE_ACTING, detail=CONFIRM_RECOGNIZING))
                self._spawn(self._confirm_asr, (pending, recording.wav_bytes), "confirm-asr")
                return
            self._confirm_recording = False
            gen = self._recording_gen
            try:
                recording = self.recorder.stop()
            except Exception as exc:
                self._deliver_locked(self._error_update(exc))
                return
            self._play_effect(gen, self._end_sound)
            if not recording.is_usable:
                self._deliver_locked(
                    HudUpdate(state=STATE_ERROR, message=SHORT_AUDIO_MESSAGE, hint=SHORT_AUDIO_HINT)
                )
                return
            self._spawn(self._run_turn, (gen, recording), "voice-turn")

    def wait_for_idle(self, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while True:
            with self._lock:
                workers = [worker for worker in self._workers if worker.is_alive()]
                self._workers = workers
            if not workers:
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            for worker in workers:
                worker.join(timeout=min(remaining, 0.05))

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            self._generation += 1
            self._cancel.set()
            pending = self._pending
            if pending is not None:
                pending.prompt_stop.set()
                pending.decision = False
                pending.done.set()
                self._pending = None
            if self._recording:
                self._recording = False
                self._confirm_recording = False
                try:
                    self.recorder.stop()
                except Exception:
                    pass

    def _spawn(self, target: Callable[..., None], args: tuple[Any, ...], name: str) -> threading.Thread:
        worker = threading.Thread(target=target, args=args, daemon=True, name=name)
        with self._lock:
            self._workers = [item for item in self._workers if item.is_alive()]
            self._workers.append(worker)
        worker.start()
        return worker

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

    def _agent_step(self, gen: int, task: str, detail: str) -> None:
        self._emit_current(
            gen,
            HudUpdate(state=STATE_ACTING, transcript=task, detail=detail, hint=ACTING_HINT),
        )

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

    def _clear_pending(self, pending: _PendingConfirmation) -> None:
        with self._lock:
            pending.prompt_stop.set()
            if self._pending is pending:
                self._pending = None

    def _request_confirmation(
        self, gen: int, summary: str, reason: str, cancel_event: threading.Event
    ) -> bool:
        pending = _PendingConfirmation(gen, summary)
        with self._lock:
            if self._closed or gen != self._generation or cancel_event.is_set():
                return False
            self._pending = pending
            self._deliver_locked(
                HudUpdate(
                    state=STATE_ACTING,
                    detail=CONFIRM_HUD_DETAIL.format(summary=summary),
                    hint=CONFIRM_HUD_HINT,
                )
            )
        prompt = CONFIRM_PROMPT_TEMPLATE.format(summary=summary)
        try:
            audio = self.client.tts(prompt)
            if audio and not cancel_event.is_set() and not pending.prompt_stop.is_set():
                self.player.play_wav(audio, pending.prompt_stop)
        except Exception as exc:
            logger.warning("确认提示语音播放失败：%s", redact(str(exc)))
        while not pending.done.wait(0.05):
            with self._lock:
                if self._closed or gen != self._generation or cancel_event.is_set():
                    self._clear_pending(pending)
                    return False
        with self._lock:
            approved = bool(pending.decision)
            self._clear_pending(pending)
            if pending.reason == "mic_error":
                return False
            return approved

    def _confirm_asr(self, pending: _PendingConfirmation, wav_bytes: bytes) -> None:
        approved = False
        reason = "denied"
        try:
            text = str(self.client.asr(wav_bytes) or "").strip()
            approved = is_confirmation(text)
            reason = "approved" if approved else "denied"
            if approved:
                self._emit_current(
                    pending.generation,
                    HudUpdate(state=STATE_ACTING, detail="已确认，继续执行…", hint=ACTING_HINT),
                )
            else:
                self._emit_current(
                    pending.generation,
                    HudUpdate(state=STATE_ACTING, detail=f"听到「{text or '空白'}」，按取消处理", hint=""),
                )
        except DeepSeekError as exc:
            reason = "asr_error"
            self._emit_current(
                pending.generation,
                HudUpdate(
                    state=STATE_ERROR,
                    message=redact(exc.user_message),
                    hint=redact(exc.hint),
                ),
            )
        except Exception as exc:
            reason = "asr_error"
            logger.exception("确认语音识别失败")
            self._emit_current(
                pending.generation,
                HudUpdate(
                    state=STATE_ERROR,
                    message=redact(str(exc) or UNEXPECTED_MESSAGE),
                    hint=RETRY_HINT,
                ),
            )
        finally:
            with self._lock:
                pending.busy = False
                pending.decision = approved
                pending.reason = reason
                pending.done.set()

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
            if self._computer_enabled:
                messages = self.conversation.messages_for(text, system_prompt=COMPUTER_SYSTEM_PROMPT)
                first_turn = self.client.chat_with_tools(messages, COMPUTER_TOOLS)
                if not self._is_current(gen):
                    return
                if first_turn.tool_calls:
                    cancel_event = self._current_cancel(gen)
                    if cancel_event is None:
                        return
                    agent = ComputerAgent(
                        client=self.client,
                        executor=self.executor,
                        capture=self.screen,
                        confirmer=lambda summary, reason, event, g=gen: self._request_confirmation(
                            g, summary, reason, event
                        ),
                        on_step=lambda detail, g=gen, t=text: self._agent_step(g, t, detail),
                        max_steps=self._max_steps,
                        timeout=self._agent_timeout,
                    )
                    try:
                        agent_result = agent.run(text, messages, first_turn, cancel_event)
                    except AgentCancelled:
                        return
                    answer = str(agent_result.summary or "").strip()
                else:
                    answer = str(first_turn.content or "").strip()
            else:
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
