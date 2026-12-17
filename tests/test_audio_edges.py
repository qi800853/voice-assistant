import io
import threading
import wave

import pytest

from tests.helpers import make_pcm
from voice_assistant.audio import AudioError, AudioPlayer, Recorder, decode_wav, encode_wav


def test_decode_rejects_invalid_and_8bit_wav():
    with pytest.raises(AudioError) as exc_info:
        decode_wav(b"not-a-wav")
    assert exc_info.value.user_message == "音频数据无法播放"
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(1)
        writer.setframerate(16000)
        writer.writeframes(b"\x80" * 100)
    with pytest.raises(AudioError) as exc_info:
        decode_wav(buffer.getvalue())
    assert exc_info.value.user_message == "音频格式不支持"


def test_play_wav_invalid_raises_and_pre_stopped_returns_false():
    player = AudioPlayer()
    with pytest.raises(AudioError) as exc_info:
        player.play_wav(b"bad")
    assert exc_info.value.user_message == "音频数据无法播放"
    stop_event = threading.Event()
    stop_event.set()
    assert player.play_wav(encode_wav(make_pcm(0.5)), stop_event) is False


def test_recorder_start_failure_maps_to_audio_error():
    def factory(rate, channels, callback):
        raise RuntimeError("no device")

    recorder = Recorder(stream_factory=factory)
    with pytest.raises(AudioError) as exc_info:
        recorder.start()
    assert exc_info.value.user_message == "无法访问麦克风，请检查录音设备"


def test_recorder_double_start_guard_and_empty_stop():
    class Stream:
        def __init__(self):
            self.started = 0
            self.stopped = 0
            self.closed = 0

        def start(self):
            self.started += 1

        def stop(self):
            self.stopped += 1

        def close(self):
            self.closed += 1

    streams: list[Stream] = []

    def factory(rate, channels, callback):
        stream = Stream()
        streams.append(stream)
        return stream

    recorder = Recorder(stream_factory=factory)
    recorder.start()
    recorder.start()
    assert len(streams) == 1 and streams[0].started == 1
    recording = recorder.stop()
    assert recording.duration_s == 0.0
    assert recording.rms == 0.0
    assert recording.is_too_short and recording.is_silent and not recording.is_usable
    with wave.open(io.BytesIO(recording.wav_bytes), "rb") as reader:
        assert reader.getnframes() == 0
        assert reader.getframerate() == 16000
        assert reader.getnchannels() == 1
        assert reader.getsampwidth() == 2
