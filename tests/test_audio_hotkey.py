import io
import wave

import numpy as np

from tests.helpers import FakeClient, FakePlayer, FakeRecorder, make_pcm, make_pipeline, make_recording, run_turn
from voice_assistant.audio import (
    SAMPLE_RATE,
    AudioError,
    Recorder,
    analyze_pcm,
    encode_wav,
    sound_path,
)
from voice_assistant.hotkey import HotkeyTracker
from voice_assistant.models import (
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECOGNIZING,
    STATE_RECORDING,
    STATE_SPEAKING,
    STATE_THINKING,
)


def test_hotkey_tracker_press_release_and_repeat():
    events: list[str] = []
    tracker = HotkeyTracker(lambda: events.append("press"), lambda: events.append("release"))
    tracker.key_down("ctrl")
    tracker.key_down("shift")
    assert events == []
    tracker.key_down("space")
    assert events == ["press"]
    tracker.key_down("space")
    tracker.key_down("space")
    assert events == ["press"]
    tracker.key_down("a")
    tracker.key_up("a")
    assert events == ["press"]
    tracker.key_up("space")
    assert events == ["press", "release"]
    tracker.key_up("ctrl")
    tracker.key_up("shift")
    assert events == ["press", "release"]
    tracker.key_down("ctrl")
    tracker.key_down("shift")
    tracker.key_down("space")
    assert events == ["press", "release", "press"]
    tracker.reset(notify=True)
    assert events == ["press", "release", "press", "release"]


def test_encode_and_analyze_wav_header():
    wav = encode_wav(make_pcm(0.5, 1000))
    with wave.open(io.BytesIO(wav), "rb") as reader:
        assert reader.getnchannels() == 1
        assert reader.getsampwidth() == 2
        assert reader.getframerate() == 16000
        assert reader.getnframes() == 8000
    duration, rms = analyze_pcm(make_pcm(1.0, 1000))
    assert abs(duration - 1.0) < 1e-6
    assert abs(rms - 1000) < 1e-6


class FakeStream:
    def __init__(self, rate: int, channels: int, callback):
        self.rate = rate
        self.channels = channels
        self.callback = callback
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True
        pcm = np.full(int(self.rate * 1.2), 1200, dtype=np.int16).tobytes()
        self.callback(pcm, int(self.rate * 1.2), None, None)

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


def test_recorder_produces_16khz_16bit_mono_wav():
    streams: list[FakeStream] = []

    def factory(rate: int, channels: int, callback):
        stream = FakeStream(rate, channels, callback)
        streams.append(stream)
        return stream

    recorder = Recorder(stream_factory=factory)
    recorder.start()
    recording = recorder.stop()
    assert streams[0].started and streams[0].stopped and streams[0].closed
    assert abs(recording.duration_s - 1.2) < 1e-6
    assert abs(recording.rms - 1200) < 1e-6
    with wave.open(io.BytesIO(recording.wav_bytes), "rb") as reader:
        assert reader.getframerate() == SAMPLE_RATE
        assert reader.getnchannels() == 1
        assert reader.getsampwidth() == 2


def test_sound_assets_exist_and_are_valid_wav():
    for name in ("voice-start.wav", "voice-end.wav"):
        path = sound_path(name)
        assert path.is_file()
        with wave.open(str(path), "rb") as reader:
            assert reader.getnframes() > 0
            assert reader.getsampwidth() == 2


def test_normal_turn_drives_audio_pipeline_and_states():
    client = FakeClient(asr_text="  今天天气  ", answer="  晴天  ")
    player = FakePlayer()
    recorder = FakeRecorder()
    pipeline, updates = make_pipeline(client=client, recorder=recorder, player=player)

    run_turn(pipeline)

    assert [update.state for update in updates] == [
        STATE_RECORDING,
        STATE_RECOGNIZING,
        STATE_THINKING,
        STATE_SPEAKING,
        STATE_IDLE,
    ]
    assert len(client.asr_calls) == 1
    assert client.asr_calls[0] == recorder.recording.wav_bytes
    assert client.tts_calls == ["晴天"]
    assert player.played == [client.tts_bytes]
    assert [path.replace("\\", "/").rsplit("/", 1)[-1] for path in player.effects] == [
        "voice-start.wav",
        "voice-end.wav",
    ]
    thinking = next(u for u in updates if u.state == STATE_THINKING)
    assert thinking.transcript == "今天天气"
    speaking = next(u for u in updates if u.state == STATE_SPEAKING)
    assert speaking.transcript == "今天天气"
    assert speaking.answer == "晴天"


def test_too_short_recording_shows_prompt_without_asr():
    client = FakeClient()
    player = FakePlayer()
    recorder = FakeRecorder(recording=make_recording(seconds=0.1, value=1000))
    pipeline, updates = make_pipeline(client=client, recorder=recorder, player=player)

    run_turn(pipeline)

    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "说话时间太短"
    assert client.asr_calls == []
    assert len(player.effects) == 2


def test_silent_recording_shows_prompt_without_asr():
    client = FakeClient()
    recorder = FakeRecorder(recording=make_recording(seconds=1.0, value=5))
    pipeline, updates = make_pipeline(client=client, recorder=recorder)

    run_turn(pipeline)

    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "说话时间太短"
    assert client.asr_calls == []


def test_microphone_start_failure_shows_error_and_release_is_ignored():
    client = FakeClient()
    recorder = FakeRecorder(start_error=AudioError("无法访问麦克风，请检查录音设备"))
    pipeline, updates = make_pipeline(client=client, recorder=recorder)

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()

    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "无法访问麦克风，请检查录音设备"
    assert client.asr_calls == []
    assert pipeline.wait_for_idle(0.2)
