"""录音、WAV 编解码、音量判定与可打断的音频播放。"""

from __future__ import annotations

import io
import threading
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .config import project_root, resource_root
from .logging_setup import get_logger

logger = get_logger("audio")

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
MIN_RECORD_SECONDS = 0.3
SILENCE_RMS_THRESHOLD = 100.0
PLAY_CHUNK_SECONDS = 0.05
RETRY_HINT = "按 Ctrl+Shift+Space 再试一次"

SOUNDS_DIR = resource_root() / "assets" / "sounds"


def sound_path(name: str) -> Path:
    return resource_root() / "assets" / "sounds" / name


class AudioError(Exception):
    def __init__(self, user_message: str, hint: str = RETRY_HINT):
        super().__init__(user_message)
        self.user_message = user_message
        self.hint = hint


@dataclass(frozen=True)
class Recording:
    wav_bytes: bytes
    duration_s: float
    rms: float

    @property
    def is_too_short(self) -> bool:
        return self.duration_s < MIN_RECORD_SECONDS

    @property
    def is_silent(self) -> bool:
        return self.rms < SILENCE_RMS_THRESHOLD

    @property
    def is_usable(self) -> bool:
        return not (self.is_too_short or self.is_silent)


def encode_wav(pcm_bytes: bytes, sample_rate: int = SAMPLE_RATE, channels: int = CHANNELS) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(SAMPLE_WIDTH)
        writer.setframerate(sample_rate)
        writer.writeframes(pcm_bytes)
    return buffer.getvalue()


def analyze_pcm(pcm_bytes: bytes, sample_rate: int = SAMPLE_RATE) -> tuple[float, float]:
    if not pcm_bytes:
        return 0.0, 0.0
    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float64)
    if samples.size == 0:
        return 0.0, 0.0
    duration = float(samples.size) / sample_rate
    rms = float(np.sqrt(np.mean(samples**2)))
    return duration, rms


def _default_stream_factory(sample_rate: int, channels: int, callback: Callable[..., Any]) -> Any:
    import sounddevice as sd

    return sd.InputStream(samplerate=sample_rate, channels=channels, dtype="int16", callback=callback)


class Recorder:
    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        stream_factory: Callable[..., Any] | None = None,
    ):
        self._sample_rate = sample_rate
        self._stream_factory = stream_factory or _default_stream_factory
        self._stream: Any = None
        self._frames: list[bytes] = []

    def start(self) -> None:
        if self._stream is not None:
            return
        frames: list[bytes] = []
        self._frames = frames

        def callback(indata: Any, frames_count: int, time_info: Any, status: Any) -> None:
            frames.append(bytes(indata))

        try:
            self._stream = self._stream_factory(self._sample_rate, CHANNELS, callback)
            self._stream.start()
        except Exception as exc:
            self._stream = None
            raise AudioError("无法访问麦克风，请检查录音设备") from exc

    def stop(self) -> Recording:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                logger.warning("关闭录音流失败：%s", exc)
        pcm = b"".join(self._frames)
        self._frames = []
        duration, rms = analyze_pcm(pcm, self._sample_rate)
        return Recording(wav_bytes=encode_wav(pcm, self._sample_rate), duration_s=duration, rms=rms)


def decode_wav(wav_bytes: bytes) -> tuple[int, int, bytes]:
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as reader:
            channels = reader.getnchannels()
            width = reader.getsampwidth()
            rate = reader.getframerate()
            frames = reader.readframes(reader.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError("音频数据无法播放") from exc
    if width != SAMPLE_WIDTH:
        raise AudioError("音频格式不支持")
    return rate, channels, frames


def apply_wav_volume(wav_bytes: bytes, percent: int | float) -> bytes:
    rate, channels, pcm = decode_wav(wav_bytes)
    level = max(0.0, min(100.0, float(percent))) / 100.0
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) * level
    scaled = np.clip(np.rint(samples), -32768, 32767).astype(np.int16)
    return encode_wav(scaled.tobytes(), sample_rate=rate, channels=channels)


class AudioPlayer:
    def __init__(self, effect_volume: int = 60):
        self._effect_volume = 0
        self.set_effect_volume(effect_volume)

    @property
    def effect_volume(self) -> int:
        return self._effect_volume

    def set_effect_volume(self, percent: int) -> None:
        self._effect_volume = max(0, min(100, int(percent)))

    def play_wav(self, wav_bytes: bytes, stop_event: threading.Event | None = None) -> bool:
        """播放 WAV；stop_event 置位后在一个分片内停下。返回 True 表示完整播完。"""
        rate, channels, pcm = decode_wav(wav_bytes)
        if stop_event is not None and stop_event.is_set():
            return False
        samples = np.frombuffer(pcm, dtype=np.int16)
        frame_step = max(int(rate * PLAY_CHUNK_SECONDS) * channels, channels)
        try:
            import sounddevice as sd

            with sd.OutputStream(samplerate=rate, channels=channels, dtype="int16") as stream:
                for start in range(0, samples.size, frame_step):
                    if stop_event is not None and stop_event.is_set():
                        return False
                    chunk = samples[start : start + frame_step]
                    if chunk.size:
                        stream.write(chunk)
            return not (stop_event is not None and stop_event.is_set())
        except AudioError:
            raise
        except Exception as exc:
            raise AudioError("无法播放音频，请检查音频输出设备") from exc

    def play_effect(self, path: Path | str) -> None:
        target = Path(path)

        volume = self._effect_volume

        def run() -> None:
            try:
                data = apply_wav_volume(target.read_bytes(), volume)
                self.play_wav(data)
            except Exception as exc:
                logger.warning("播放音效失败：%s", exc)

        threading.Thread(target=run, daemon=True, name="sound-effect").start()
