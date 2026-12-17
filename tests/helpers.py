from __future__ import annotations

import threading
from typing import Any

import numpy as np

from voice_assistant.audio import SAMPLE_RATE, Recording, analyze_pcm, encode_wav
from voice_assistant.pipeline import Pipeline


def make_pcm(seconds: float = 1.0, value: int = 1000, rate: int = SAMPLE_RATE) -> bytes:
    samples = np.full(int(rate * seconds), value, dtype=np.int16)
    return samples.tobytes()


def make_recording(seconds: float = 1.0, value: int = 1000) -> Recording:
    pcm = make_pcm(seconds, value)
    duration, rms = analyze_pcm(pcm)
    return Recording(wav_bytes=encode_wav(pcm), duration_s=duration, rms=rms)


class FakeRecorder:
    def __init__(
        self,
        recording: Recording | None = None,
        start_error: Exception | None = None,
        stop_error: Exception | None = None,
    ):
        self.recording = recording or make_recording()
        self.start_error = start_error
        self.stop_error = stop_error
        self.started = 0
        self.stopped = 0

    def start(self) -> None:
        if self.start_error is not None:
            raise self.start_error
        self.started += 1

    def stop(self) -> Recording:
        if self.stop_error is not None:
            raise self.stop_error
        self.stopped += 1
        return self.recording


class FakePlayer:
    def __init__(self, play_impl: Any = None):
        self.effects: list[str] = []
        self.played: list[bytes] = []
        self.play_impl = play_impl
        self.play_started = threading.Event()
        self.stop_seen = threading.Event()
        self._lock = threading.Lock()

    def play_effect(self, path: Any) -> None:
        with self._lock:
            self.effects.append(str(path))

    def play_wav(self, wav_bytes: bytes, stop_event: threading.Event | None = None) -> bool:
        with self._lock:
            self.played.append(wav_bytes)
        if self.play_impl is not None:
            return bool(self.play_impl(wav_bytes, stop_event))
        return True


class FakeClient:
    def __init__(
        self,
        asr_text: str = "你好",
        answer: str = "你好呀",
        tts_bytes: bytes = b"RIFFfake-audio",
        has_api_key: bool = True,
        asr_error: Exception | None = None,
        chat_error: Exception | None = None,
        tts_error: Exception | None = None,
        chat_delay_event: threading.Event | None = None,
    ):
        self.has_api_key = has_api_key
        self.asr_text = asr_text
        self.answer = answer
        self.tts_bytes = tts_bytes
        self.asr_error = asr_error
        self.chat_error = chat_error
        self.tts_error = tts_error
        self.chat_delay_event = chat_delay_event
        self.asr_calls: list[bytes] = []
        self.chat_messages: list[list[dict[str, str]]] = []
        self.tts_calls: list[str] = []
        self.chat_started = threading.Event()
        self._lock = threading.Lock()

    def asr(self, wav_bytes: bytes) -> str:
        with self._lock:
            self.asr_calls.append(wav_bytes)
        if self.asr_error is not None:
            raise self.asr_error
        return self.asr_text

    def chat(self, messages: list[dict[str, str]]) -> str:
        with self._lock:
            self.chat_messages.append([dict(m) for m in messages])
        self.chat_started.set()
        if self.chat_delay_event is not None:
            self.chat_delay_event.wait(3)
        if self.chat_error is not None:
            raise self.chat_error
        return self.answer

    def tts(self, text: str) -> bytes:
        with self._lock:
            self.tts_calls.append(text)
        if self.tts_error is not None:
            raise self.tts_error
        return self.tts_bytes


def make_pipeline(client: Any = None, recorder: Any = None, player: Any = None, conversation: Any = None):
    updates: list[Any] = []
    lock = threading.Lock()

    def on_update(update: Any) -> None:
        with lock:
            updates.append(update)

    pipeline = Pipeline(
        client=client or FakeClient(),
        recorder=recorder or FakeRecorder(),
        player=player or FakePlayer(),
        conversation=conversation,
        on_update=on_update,
    )
    return pipeline, updates


def run_turn(pipeline: Pipeline, timeout: float = 3.0) -> None:
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(timeout), "管线未在超时内回到空闲"
