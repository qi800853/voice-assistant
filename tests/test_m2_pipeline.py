import threading
import time

from PySide6.QtWidgets import QLabel

from tests.helpers import FakePlayer, FakeRecorder
from tests.m2_helpers import FakeScreen, RecordingBackend, ScriptedToolClient, make_turn
from voice_assistant.executor import Executor
from voice_assistant.hud import HudWindow
from voice_assistant.models import (
    STATE_ACTING,
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECORDING,
    STATE_SPEAKING,
)
from voice_assistant.pipeline import Pipeline
from voice_assistant.screen import UAC_MESSAGE


def wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def make_computer_pipeline(turns, *, screen=None, backend=None, player=None, recorder=None):
    client = ScriptedToolClient(turns)
    screen = screen or FakeScreen()
    backend = backend or RecordingBackend()
    executor = Executor(backend=backend, bounds=(screen.width, screen.height))
    recorder = recorder or FakeRecorder()
    player = player or FakePlayer()
    updates = []
    lock = threading.Lock()

    def on_update(update):
        with lock:
            updates.append(update)

    pipeline = Pipeline(
        client=client,
        recorder=recorder,
        player=player,
        on_update=on_update,
        screen=screen,
        executor=executor,
    )
    return pipeline, updates, client, screen, backend, player, recorder


def test_normal_question_with_computer_enabled_behaves_like_m1():
    turns = [make_turn(content="你好，我是语音助手。")]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(turns)
    client.asr_text = "你是谁"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)

    assert [update.state for update in updates] == [
        STATE_RECORDING,
        "recognizing",
        "thinking",
        STATE_SPEAKING,
        STATE_IDLE,
    ]
    speaking = next(update for update in updates if update.state == STATE_SPEAKING)
    assert speaking.answer == "你好，我是语音助手。"
    assert backend.calls == []
    assert screen.screenshots == 0
    tool_names = [tool["function"]["name"] for tool in client.tools_log[0]]
    assert "computer_screenshot" in tool_names
    assert player.played == [client.tts_bytes]


def test_computer_operation_flow_through_pipeline_shows_steps_and_speaks_summary():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_open_app", {"app": "notepad", "description": "打开记事本"})]),
        make_turn(
            calls=[
                ("computer_click", {"x": 100, "y": 120, "description": "点击记事本编辑区"}),
                ("computer_type", {"text": "今天的待办：买菜", "description": "输入待办文字"}),
            ]
        ),
        make_turn(content="已在记事本输入今天的待办。"),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(turns)
    client.asr_text = "帮我打开记事本并输入今天的待办"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)

    states = [update.state for update in updates]
    assert states[0] == STATE_RECORDING
    assert STATE_ACTING in states
    assert states[-1] == STATE_IDLE
    acting = [update for update in updates if update.state == STATE_ACTING]
    assert any("查看屏幕" in update.detail for update in acting)
    assert any("打开记事本" in update.detail for update in acting)
    assert all(update.transcript == "帮我打开记事本并输入今天的待办" for update in acting)

    assert [call[0] for call in backend.calls] == ["open_app", "click", "type_text"]
    assert screen.screenshots == 1
    speaking = [update for update in updates if update.state == STATE_SPEAKING][-1]
    assert speaking.transcript == "帮我打开记事本并输入今天的待办"
    assert speaking.answer == "已在记事本输入今天的待办。"
    assert client.tts_calls[-1] == "已在记事本输入今天的待办。"


def test_high_risk_confirmation_by_voice_approve_executes_action():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
        make_turn(content="消息已发送。"),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(turns)
    client.asr_text = "帮我发送消息"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(
        lambda: any(u.state == STATE_ACTING and "需要确认" in u.detail for u in updates)
    ), "未进入等待确认状态"
    assert backend.calls == []
    assert any("确认" in text for text in client.tts_calls)

    client.asr_text = "确认"
    pipeline.on_hotkey_press()
    assert updates[-1].state == STATE_ACTING
    assert "确认" in updates[-1].detail
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)

    assert [call[0] for call in backend.calls] == ["click"]
    assert backend.calls[0][1] == (10, 20)
    assert updates[-1].state == STATE_IDLE
    speaking = [u for u in updates if u.state == STATE_SPEAKING][-1]
    assert speaking.answer == "消息已发送。"
    assert any(u.state == STATE_ACTING and "已确认" in u.detail for u in updates)
    assert recorder.started == 2
    assert len(client.asr_calls) == 2


def test_high_risk_confirmation_denied_by_voice_cancels_without_executing():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(turns)
    client.asr_text = "帮我发送消息"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(
        lambda: any(u.state == STATE_ACTING and "需要确认" in u.detail for u in updates)
    )
    client.asr_text = "取消"
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)

    assert backend.calls == []
    assert updates[-1].state == STATE_IDLE
    speaking = [u for u in updates if u.state == STATE_SPEAKING][-1]
    assert "已取消" in speaking.answer and "未执行" in speaking.answer
    assert any(u.state == STATE_ACTING and "按取消处理" in u.detail for u in updates)


def test_hotkey_during_acting_aborts_operation_and_starts_new_recording():
    turns = [
        make_turn(calls=[("computer_wait", {"seconds": 5, "description": "等待应用加载"})]),
        make_turn(content="这是新问题的回答。"),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(turns)
    client.asr_text = "帮我打开记事本"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(lambda: any(u.state == STATE_ACTING and "等待应用加载" in u.detail for u in updates))

    pipeline.on_hotkey_press()
    assert updates[-1].state == STATE_RECORDING
    assert pipeline.wait_for_idle(2), "中止后旧轮次未及时退出"

    client.asr_text = "你好"
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)
    assert updates[-1].state == STATE_IDLE
    speaking = [u for u in updates if u.state == STATE_SPEAKING][-1]
    assert speaking.answer == "这是新问题的回答。"
    assert backend.calls == []


def test_locked_screen_gives_readable_result_not_crash():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 1, "y": 2, "description": "点击确定"})]),
        make_turn(content="屏幕被系统提示占用，暂时无法操作。"),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_computer_pipeline(
        turns, screen=FakeScreen(blocked=UAC_MESSAGE)
    )
    client.asr_text = "帮我点确定"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)

    assert screen.screenshots == 0
    assert backend.calls == []
    assert updates[-1].state == STATE_IDLE
    speaking = [u for u in updates if u.state == STATE_SPEAKING][-1]
    assert "系统提示占用" in speaking.answer


def test_hud_displays_acting_detail_and_hint(qapp):
    hud = HudWindow()
    hud.show()
    qapp.processEvents()
    from voice_assistant.models import HudUpdate

    hud.apply_update(
        HudUpdate(state=STATE_ACTING, transcript="任务", detail="查看屏幕（记事本）", hint="再按热键可打断")
    )
    label = hud.findChild(QLabel, "hudLabel")
    sub = hud.findChild(QLabel, "hudSub")
    kbd = hud.findChild(QLabel, "hudKbd")
    assert label.text() == "正在操作…"
    assert sub.isVisible() and sub.text() == "查看屏幕（记事本）"
    assert kbd.isVisible() and kbd.text() == "再按热键可打断"
    hud.close()
