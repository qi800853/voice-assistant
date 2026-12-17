import threading
import time

from tests.helpers import FakeClient, FakePlayer, FakeRecorder, make_pipeline, run_turn
from voice_assistant.conversation import MAX_TURNS, Conversation
from voice_assistant.deepseek import DeepSeekError
from voice_assistant.models import STATE_ERROR, STATE_IDLE, STATE_RECORDING, STATE_SPEAKING


def test_multi_turn_context_is_sent_and_kept():
    client = FakeClient(asr_text="第一个问题", answer="第一个回答")
    pipeline, _ = make_pipeline(client=client)

    run_turn(pipeline)
    client.asr_text = "第二个问题"
    client.answer = "第二个回答"
    run_turn(pipeline)

    first_messages = client.chat_messages[0]
    assert [m["role"] for m in first_messages] == ["system", "user"]
    assert first_messages[-1]["content"] == "第一个问题"
    second_messages = client.chat_messages[1]
    assert [m["role"] for m in second_messages] == ["system", "user", "assistant", "user"]
    assert second_messages[1]["content"] == "第一个问题"
    assert second_messages[2]["content"] == "第一个回答"
    assert second_messages[3]["content"] == "第二个问题"
    assert len(pipeline.conversation) == 2


def test_context_keeps_only_last_ten_turns():
    client = FakeClient()
    pipeline, _ = make_pipeline(client=client)
    for index in range(1, 13):
        client.asr_text = f"问题{index}"
        client.answer = f"回答{index}"
        run_turn(pipeline)

    assert len(pipeline.conversation) == MAX_TURNS
    messages = pipeline.conversation.messages_for("最新问题")
    assert messages[0]["role"] == "system"
    assert len(messages) == 1 + MAX_TURNS * 2 + 1
    contents = [m["content"] for m in messages]
    assert "问题3" in contents and "回答3" in contents
    assert "问题12" in contents and "回答12" in contents
    assert "问题2" not in contents and "回答2" not in contents
    assert contents[-1] == "最新问题"


def test_restart_starts_with_empty_history():
    client_one = FakeClient(asr_text="旧问题", answer="旧回答")
    pipeline_one, _ = make_pipeline(client=client_one)
    run_turn(pipeline_one)

    client_two = FakeClient(asr_text="新问题", answer="新回答")
    pipeline_two, _ = make_pipeline(client=client_two)
    run_turn(pipeline_two)

    messages = client_two.chat_messages[0]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[-1]["content"] == "新问题"
    assert len(Conversation()) == 0


def test_new_hotkey_press_interrupts_playback_and_old_turn_stays_silent():
    play_started = threading.Event()
    stop_seen = threading.Event()
    play_calls = {"n": 0}

    def blocking_play(wav_bytes, stop_event):
        play_calls["n"] += 1
        if play_calls["n"] > 1:
            return True
        play_started.set()
        if stop_event is not None and stop_event.wait(3):
            stop_seen.set()
            return False
        return True

    client = FakeClient(asr_text="第一问", answer="第一答", tts_bytes=b"audio-1")
    player = FakePlayer(play_impl=blocking_play)
    pipeline, updates = make_pipeline(client=client, player=player)

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert play_started.wait(3), "TTS 播报未开始"
    assert updates[-1].state == STATE_SPEAKING

    pipeline.on_hotkey_press()
    assert updates[-1].state == STATE_RECORDING
    assert stop_seen.wait(1.5), "旧 TTS 播放未被立即停止"
    mark = len(updates)
    assert pipeline.wait_for_idle(1.5)
    time.sleep(0.05)
    assert [u.state for u in updates[mark:]] == [], "旧轮次在被打断后仍写入了状态"

    client.asr_text = "第二问"
    client.answer = "第二答"
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)
    assert updates[-1].state == STATE_IDLE
    assert updates[-1].answer == ""
    speaking_updates = [u for u in updates if u.state == STATE_SPEAKING]
    assert speaking_updates[-1].answer == "第二答"


def test_slow_previous_answer_cannot_overwrite_new_recording():
    chat_release = threading.Event()
    client = FakeClient(asr_text="慢问题", answer="慢回答", chat_delay_event=chat_release)
    pipeline, updates = make_pipeline(client=client)

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert client.chat_started.wait(3), "第一轮未进入对话"

    client.chat_delay_event = None
    client.asr_text = "快问题"
    client.answer = "快回答"
    pipeline.on_hotkey_press()
    assert updates[-1].state == STATE_RECORDING

    chat_release.set()
    assert pipeline.wait_for_idle(2)
    time.sleep(0.05)
    assert updates[-1].state == STATE_RECORDING
    assert [u.state for u in updates if u.state == STATE_SPEAKING] == []

    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)
    speaking = [u for u in updates if u.state == STATE_SPEAKING]
    assert speaking[-1].answer == "快回答"


def test_deepseek_error_shows_readable_error_and_app_recovers():
    client = FakeClient(asr_error=DeepSeekError("服务繁忙，请稍后重试", "再按住 Ctrl+Shift+Space 试一次", status_code=503))
    pipeline, updates = make_pipeline(client=client)

    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert updates[-1].message == "服务繁忙，请稍后重试"
    assert updates[-1].hint == "再按住 Ctrl+Shift+Space 试一次"

    client.asr_error = None
    run_turn(pipeline)
    assert updates[-1].state == STATE_IDLE


def test_error_message_never_contains_secret_text():
    secret = "sk-pipeline-secret-9999"
    client = FakeClient(asr_error=RuntimeError(f"boom {secret}"))
    pipeline, updates = make_pipeline(client=client)
    run_turn(pipeline)
    assert updates[-1].state == STATE_ERROR
    assert secret not in updates[-1].message
