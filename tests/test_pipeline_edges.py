import httpx
import pytest

from tests.helpers import FakeClient, FakePlayer, FakeRecorder, make_pipeline, run_turn
from voice_assistant.audio import AudioError
from voice_assistant.deepseek import DeepSeekClient, DeepSeekError
from voice_assistant.models import STATE_ERROR, STATE_IDLE, STATE_RECORDING


def test_release_without_press_and_duplicate_press_are_ignored():
    client = FakeClient()
    recorder = FakeRecorder()
    player = FakePlayer()
    pipeline, updates = make_pipeline(client=client, recorder=recorder, player=player)

    pipeline.on_hotkey_release()
    assert updates == [] and recorder.stopped == 0

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_press()
    assert recorder.started == 1
    assert len(player.effects) == 1
    assert [update.state for update in updates] == [STATE_RECORDING]

    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(2)
    assert updates[-1].state == STATE_IDLE


def test_empty_transcript_and_empty_answer_show_errors():
    client = FakeClient(asr_text="   ")
    pipeline, updates = make_pipeline(client=client)

    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "没有识别到语音"

    client.asr_text = "问题"
    client.answer = "  "
    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "没有收到回答"
    assert len(pipeline.conversation) == 0


def test_recorder_stop_failure_and_tts_failure_are_readable_and_recoverable():
    client = FakeClient(tts_error=DeepSeekError("语音合成失败，请稍后再试", "再按住 Ctrl+Shift+Space 试一次"))
    pipeline, updates = make_pipeline(client=client)

    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "语音合成失败，请稍后再试"
    assert len(pipeline.conversation) == 1

    client.tts_error = None
    run_turn(pipeline)
    assert updates[-1].state == STATE_IDLE

    recorder_fail = FakeRecorder(stop_error=AudioError("录音设备异常"))
    pipeline2, updates2 = make_pipeline(recorder=recorder_fail)
    run_turn(pipeline2)
    assert updates2[-1].state == STATE_ERROR
    assert updates2[-1].message == "录音设备异常"


def test_failed_turn_not_added_to_history():
    client = FakeClient(asr_error=DeepSeekError("服务繁忙，请稍后重试"))
    pipeline, updates = make_pipeline(client=client)

    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert len(pipeline.conversation) == 0

    client.asr_error = None
    client.asr_text = "新问题"
    client.answer = "新回答"
    run_turn(pipeline)
    messages = client.chat_messages[-1]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[-1]["content"] == "新问题"


def test_missing_key_at_runtime_with_real_client_reports_config_error():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"text": "x"})

    client = DeepSeekClient(None, transport=httpx.MockTransport(handler))
    pipeline, updates = make_pipeline(client=client)
    assert pipeline.initial_update().message == "未配置 DeepSeek API Key"

    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "未配置 DeepSeek API Key"
    assert "DEEPSEEK_API_KEY" in updates[-1].hint
    assert calls == []


def test_shutdown_during_recording_stops_recorder_and_ignores_release():
    recorder = FakeRecorder()
    pipeline, updates = make_pipeline(recorder=recorder)
    pipeline.on_hotkey_press()
    pipeline.shutdown()
    assert recorder.stopped == 1 and recorder.started == 1
    before = len(updates)
    pipeline.on_hotkey_release()
    pipeline.on_hotkey_press()
    assert len(updates) == before
    assert recorder.started == 1
