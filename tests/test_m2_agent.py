import threading
import time

import httpx
import pytest

from voice_assistant.computer_agent import COMPUTER_SYSTEM_PROMPT, COMPUTER_TOOLS, AgentCancelled, ComputerAgent
from voice_assistant.deepseek import AssistantTurn, DeepSeekClient, DeepSeekError, ToolCall
from voice_assistant.executor import Executor
from tests.m2_helpers import FakeScreen, RecordingBackend, ScriptedToolClient, make_turn


def build_agent(turns, *, screen=None, backend=None, confirmer=None, on_step=None, max_steps=20, timeout=90.0, clock=None):
    client = ScriptedToolClient(turns)
    screen = screen or FakeScreen()
    backend = backend or RecordingBackend()
    steps: list[str] = []
    confirmations: list[tuple[str, str]] = []

    def confirm(summary, reason, cancel_event):
        confirmations.append((summary, reason))
        if confirmer is not None:
            return confirmer(summary, reason, cancel_event)
        return True

    executor = Executor(backend=backend, bounds=(screen.width, screen.height))
    agent = ComputerAgent(
        client=client,
        executor=executor,
        capture=screen,
        confirmer=confirm,
        on_step=on_step or steps.append,
        max_steps=max_steps,
        timeout=timeout,
        clock=clock or time.monotonic,
    )
    return agent, client, screen, backend, steps, confirmations


def start_agent(agent, client, task="帮我打开记事本"):
    messages = [
        {"role": "system", "content": COMPUTER_SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]
    first_turn = client.chat_with_tools(messages, COMPUTER_TOOLS)
    return messages, first_turn


def test_agent_runs_multi_step_tools_and_returns_screenshot_to_model():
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
    agent, client, screen, backend, steps, confirmations = build_agent(turns)
    messages, first_turn = start_agent(agent, client)
    cancel_event = threading.Event()

    result = agent.run("帮我打开记事本", messages, first_turn, cancel_event)

    assert result.summary == "已在记事本输入今天的待办。"
    assert [call[0] for call in backend.calls] == ["open_app", "click", "type_text"]
    assert backend.calls[0][1] == ("notepad",)
    assert backend.calls[1][1] == (100, 120)
    assert backend.calls[2][1] == ("今天的待办：买菜",)
    assert screen.screenshots == 1
    assert any("查看屏幕" in step for step in steps)
    assert any("打开记事本" in step for step in steps)
    assert confirmations == []

    last_messages = client.messages_log[-1]
    tool_with_image = [
        message
        for message in last_messages
        if message.get("role") == "tool" and isinstance(message.get("content"), list)
    ]
    assert tool_with_image, "截图应以图片块形式回传给模型"
    blocks = tool_with_image[0]["content"]
    assert blocks[0]["type"] == "text" and "1920x1080" in blocks[0]["text"]
    assert blocks[1]["type"] == "image_url"
    assert blocks[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_agent_requires_confirmation_for_high_risk_and_executes_when_approved():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
        make_turn(content="消息已发送。"),
    ]
    agent, client, screen, backend, steps, confirmations = build_agent(turns, confirmer=lambda s, r, e: True)
    messages, first_turn = start_agent(agent, client)
    result = agent.run("帮我发送消息", messages, first_turn, threading.Event())

    assert result.summary == "消息已发送。"
    assert len(confirmations) == 1
    assert "发送" in confirmations[0][0]
    assert "高风险" in confirmations[0][1]
    assert [call[0] for call in backend.calls] == ["click"]
    assert any("等待确认" in step for step in steps)
    assert any("已确认" in step for step in steps)


def test_agent_high_risk_cancelled_does_not_execute_or_call_model_again():
    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击发送按钮"})]),
    ]
    agent, client, screen, backend, steps, confirmations = build_agent(turns, confirmer=lambda s, r, e: False)
    messages, first_turn = start_agent(agent, client)
    result = agent.run("帮我发送消息", messages, first_turn, threading.Event())

    assert result.cancelled is True
    assert "取消" in result.summary and "未执行" in result.summary
    assert backend.calls == []
    assert len(client.messages_log) == 2


def test_agent_stops_at_max_steps():
    turns = [make_turn(calls=[("computer_screenshot", {})])] * 4
    agent, client, screen, backend, steps, _ = build_agent(turns, max_steps=2)
    messages, first_turn = start_agent(agent, client)
    result = agent.run("看看屏幕", messages, first_turn, threading.Event())

    assert "最大操作步数" in result.summary
    assert result.finished is False
    assert screen.screenshots == 2
    assert backend.calls == []


def test_agent_stops_on_timeout():
    now = [0.0]

    def clock():
        now[0] += 30.0
        return now[0]

    turns = [make_turn(calls=[("computer_click", {"x": 1, "y": 2, "description": "点击按钮"})])]
    agent, client, screen, backend, steps, _ = build_agent(turns, timeout=20.0, clock=clock)
    messages, first_turn = start_agent(agent, client)
    result = agent.run("点一下", messages, first_turn, threading.Event())

    assert "超时" in result.summary
    assert backend.calls == []


def test_agent_cancelled_before_run_and_during_wait():
    turns = [make_turn(calls=[("computer_click", {"x": 1, "y": 2, "description": "点击按钮"})])]
    agent, client, screen, backend, steps, _ = build_agent(turns)
    messages, first_turn = start_agent(agent, client)
    cancel_event = threading.Event()
    cancel_event.set()
    with pytest.raises(AgentCancelled):
        agent.run("点一下", messages, first_turn, cancel_event)
    assert backend.calls == []

    cancel_event = threading.Event()
    turns = [make_turn(calls=[("computer_wait", {"seconds": 5, "description": "等待加载"})])]
    agent, client, screen, backend, steps, _ = build_agent(
        turns, on_step=lambda detail: cancel_event.set()
    )
    messages, first_turn = start_agent(agent, client)
    started = time.monotonic()
    with pytest.raises(AgentCancelled):
        agent.run("等一下", messages, first_turn, cancel_event)
    assert time.monotonic() - started < 1.0
    assert backend.calls == []


def test_agent_reports_blocked_desktop_without_executing():
    from voice_assistant.screen import UAC_MESSAGE

    turns = [
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 1, "y": 2, "description": "点击确定"})]),
        make_turn(content="当前被 UAC 提示占用，无法操作。"),
    ]
    agent, client, screen, backend, steps, _ = build_agent(
        turns, screen=FakeScreen(blocked=UAC_MESSAGE)
    )
    messages, first_turn = start_agent(agent, client)
    result = agent.run("帮我点确定", messages, first_turn, threading.Event())

    assert "UAC" in result.summary
    assert screen.screenshots == 0
    assert backend.calls == []
    assert any("UAC" in step for step in steps)
    tool_texts = [
        message.get("content")
        for message in client.messages_log[-1]
        if message.get("role") == "tool"
    ]
    assert any(isinstance(text, str) and UAC_MESSAGE in text for text in tool_texts)


def test_agent_handles_bad_arguments_and_unknown_tool():
    bad_call = ToolCall("call_bad", "computer_click", {}, "{bad", parse_error="参数不是合法 JSON")
    first_turn = AssistantTurn(
        content="",
        tool_calls=[bad_call, ToolCall("call_unknown", "computer_fly", {}, "{}")],
        raw_message={"role": "assistant", "content": "", "tool_calls": []},
    )
    client = ScriptedToolClient([make_turn(content="工具参数有误，已停止。")])
    backend = RecordingBackend()
    agent = ComputerAgent(
        client=client,
        executor=Executor(backend=backend, bounds=(1920, 1080)),
        capture=FakeScreen(),
        confirmer=lambda s, r, e: True,
    )
    messages = [{"role": "user", "content": "帮我操作"}]
    result = agent.run("帮我操作", messages, first_turn, threading.Event())
    assert result.summary == "工具参数有误，已停止。"
    assert backend.calls == []
    tool_messages = [m for m in client.messages_log[-1] if m.get("role") == "tool"]
    assert "参数无效" in tool_messages[0]["content"]
    assert "不支持的工具" in tool_messages[1]["content"]


def test_chat_with_tools_request_and_parsing_via_mock_transport():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.json() if hasattr(request, "json") else None
        import json

        seen["body"] = json.loads(request.read())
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
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "computer_click",
                                        "arguments": '{"x": 5, "y": 6, "description": "点击"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    client = DeepSeekClient("sk-m2-test-12345678", transport=httpx.MockTransport(handler), retry_delay=0, sleep=lambda s: None)
    messages = [
        {"role": "user", "content": "点一下"},
        {
            "role": "tool",
            "tool_call_id": "call_0",
            "content": [
                {"type": "text", "text": "截图"},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}},
            ],
        },
    ]
    turn = client.chat_with_tools(messages, COMPUTER_TOOLS)
    assert seen["body"]["thinking"] == {"type": "disabled"}
    assert seen["body"]["tools"] == COMPUTER_TOOLS
    assert seen["body"]["messages"] == messages
    assert turn.content == ""
    assert turn.tool_calls[0].name == "computer_click"
    assert turn.tool_calls[0].arguments == {"x": 5, "y": 6, "description": "点击"}
    assert turn.raw_message["tool_calls"][0]["id"] == "call_1"


def test_chat_with_tools_handles_bad_json_and_empty_response():
    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {"id": "c1", "type": "function", "function": {"name": "computer_click", "arguments": "{oops"}}
                            ],
                        }
                    }
                ]
            },
        )

    client = DeepSeekClient("sk-m2-test-12345678", transport=httpx.MockTransport(bad_json_handler), retry_delay=0, sleep=lambda s: None)
    turn = client.chat_with_tools([{"role": "user", "content": "hi"}], COMPUTER_TOOLS)
    assert turn.tool_calls[0].parse_error and "JSON" in turn.tool_calls[0].parse_error

    empty_client = DeepSeekClient(
        "sk-m2-test-12345678",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]})
        ),
        retry_delay=0,
        sleep=lambda s: None,
    )
    with pytest.raises(DeepSeekError):
        empty_client.chat_with_tools([{"role": "user", "content": "hi"}], COMPUTER_TOOLS)

def test_agent_requires_screenshot_before_other_actions():
    turns = [
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击按钮"})]),
        make_turn(calls=[("computer_screenshot", {})]),
        make_turn(calls=[("computer_click", {"x": 10, "y": 20, "description": "点击按钮"})]),
        make_turn(content="已点击按钮。"),
    ]
    agent, client, screen, backend, steps, confirmations = build_agent(turns)
    messages, first_turn = start_agent(agent, client)
    result = agent.run("点一下按钮", messages, first_turn, threading.Event())

    assert result.summary == "已点击按钮。"
    assert [call[0] for call in backend.calls] == ["click"]
    first_tool_texts = [
        message.get("content")
        for message in client.messages_log[1]
        if message.get("role") == "tool"
    ]
    assert any("computer_screenshot" in str(text) for text in first_tool_texts)
    assert confirmations == []
