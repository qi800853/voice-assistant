import json
import threading
import time

import httpx

from tests.helpers import FakePlayer, FakeRecorder, make_recording
from tests.m2_helpers import FakeScreen, RecordingBackend, ScriptedToolClient, make_turn
from voice_assistant.computer_agent import COMPUTER_SYSTEM_PROMPT, COMPUTER_TOOLS, ComputerAgent
from voice_assistant.deepseek import DeepSeekClient
from voice_assistant.executor import Executor
from voice_assistant.models import STATE_ACTING, STATE_ERROR, STATE_IDLE, STATE_SPEAKING
from voice_assistant.pipeline import Pipeline


def wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def make_pipeline(turns, *, screen=None, backend=None, player=None, recorder=None):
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


def test_agent_maps_all_computer_tools_to_executor_calls():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(
            calls=[
                ("computer_move", {"x": 5, "y": 6, "description": "移动到按钮"}),
                ("computer_drag", {"x1": 1, "y1": 2, "x2": 30, "y2": 40, "description": "拖动滑块"}),
                ("computer_scroll", {"amount": -3, "x": 50, "y": 60, "description": "向下滚动"}),
                ("computer_press_key", {"key": "enter", "description": "按回车"}),
                ("computer_hotkey", {"keys": ["ctrl", "s"], "description": "保存"}),
                ("computer_click", {"x": 11, "y": 22, "clicks": 2, "description": "双击图标"}),
                ("computer_click", {"x": 12, "y": 23, "button": "right", "description": "右键菜单"}),
            ]
        ),
        make_turn(content="动作已执行。"),
    ]
    client = ScriptedToolClient(turns)
    backend = RecordingBackend()
    agent = ComputerAgent(
        client=client,
        executor=Executor(backend=backend, bounds=(1920, 1080)),
        capture=FakeScreen(),
        confirmer=lambda s, r, e: True,
    )
    messages = [{"role": "system", "content": COMPUTER_SYSTEM_PROMPT}, {"role": "user", "content": "操作一下"}]
    first = client.chat_with_tools(messages, COMPUTER_TOOLS)
    result = agent.run("操作一下", messages, first, threading.Event())
    assert result.summary == "动作已执行。"
    names = [call[0] for call in backend.calls]
    assert names == ["move", "drag", "scroll", "press_key", "hotkey", "click", "click"]
    assert backend.calls[0][1] == (5, 6)
    assert backend.calls[1][1] == (1, 2, 30, 40)
    assert backend.calls[2][1] == (-3,) and backend.calls[2][2] == {"x": 50, "y": 60}
    assert backend.calls[3][1] == ("enter",)
    assert backend.calls[4][1] == (["ctrl", "s"],)
    assert backend.calls[5][2]["clicks"] == 2
    assert backend.calls[6][2]["button"] == "right"


def test_agent_finish_stops_with_default_summary_when_empty():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_finish", {"summary": ""})]),
        make_turn(content="不应再被调用"),
    ]
    client = ScriptedToolClient(turns)
    agent = ComputerAgent(
        client=client,
        executor=Executor(backend=RecordingBackend(), bounds=(1920, 1080)),
        capture=FakeScreen(),
        confirmer=lambda s, r, e: True,
    )
    messages = [{"role": "system", "content": COMPUTER_SYSTEM_PROMPT}, {"role": "user", "content": "打开看看"}]
    first = client.chat_with_tools(messages, COMPUTER_TOOLS)
    result = agent.run("打开看看", messages, first, threading.Event())
    assert result.summary == "操作完成。"
    assert len(client.messages_log) == 2


def test_confirmation_prompt_tts_failure_still_waits_for_voice_confirmation():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
        make_turn(content="消息已发送。"),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_pipeline(turns)
    client.tts_error = RuntimeError("tts boom")
    client.asr_text = "帮我发送消息"

    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(lambda: any(u.state == STATE_ACTING and "需要确认" in u.detail for u in updates))
    assert backend.calls == []

    client.tts_error = None
    client.asr_text = "确认"
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)
    assert [call[0] for call in backend.calls] == ["click"]
    assert updates[-1].state == STATE_IDLE
    assert [u for u in updates if u.state == STATE_SPEAKING][-1].answer == "消息已发送。"


def test_confirmation_with_too_short_audio_cancels_and_shows_prompt():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_pipeline(turns)
    client.asr_text = "帮我发送消息"
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(lambda: any(u.state == STATE_ACTING and "需要确认" in u.detail for u in updates))

    recorder.recording = make_recording(seconds=0.1, value=1000)
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert pipeline.wait_for_idle(3)
    assert backend.calls == []
    assert any(u.state == STATE_ERROR and u.message == "说话时间太短" for u in updates)
    assert [u for u in updates if u.state == STATE_SPEAKING][-1].answer.startswith("已取消操作")


def test_shutdown_while_waiting_confirmation_wakes_worker_and_does_not_execute():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
    ]
    pipeline, updates, client, screen, backend, player, recorder = make_pipeline(turns)
    client.asr_text = "帮我发送消息"
    pipeline.on_hotkey_press()
    pipeline.on_hotkey_release()
    assert wait_until(lambda: any(u.state == STATE_ACTING and "需要确认" in u.detail for u in updates))
    pipeline.shutdown()
    assert pipeline.wait_for_idle(2)
    assert backend.calls == []


def test_chat_with_tools_retries_503_then_parses_tool_calls():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": {"message": "busy"}})
        body = json.loads(request.read())
        assert body["thinking"] == {"type": "disabled"}
        assert len(body["tools"]) == len(COMPUTER_TOOLS)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "c9",
                                    "type": "function",
                                    "function": {"name": "computer_screenshot", "arguments": "{}"},
                                }
                            ],
                        }
                    }
                ]
            },
        )

    sleeps = []
    client = DeepSeekClient(
        "sk-m2-edge-12345678",
        transport=httpx.MockTransport(handler),
        retry_delay=0.1,
        sleep=sleeps.append,
    )
    turn = client.chat_with_tools([{"role": "user", "content": "看看屏幕"}], COMPUTER_TOOLS)
    assert calls["n"] == 2
    assert sleeps == [0.1]
    assert turn.tool_calls[0].name == "computer_screenshot"
