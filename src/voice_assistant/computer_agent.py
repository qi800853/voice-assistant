"""Computer Use 代理：截图 → 模型工具调用 → 本机执行 → 结果回传的多步循环。"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .deepseek import AssistantTurn, ToolCall
from .logging_setup import get_logger
from .safety import assess_risk
from .screen import ScreenError

logger = get_logger("computer_agent")

DEFAULT_MAX_STEPS = 20
DEFAULT_TIMEOUT_SECONDS = 90.0
MAX_STEPS_SUMMARY = "已达到最大操作步数（{max_steps} 步），已停止操作。"
TIMEOUT_SUMMARY = "操作超时，已停止操作。"
DEFAULT_FINISH_SUMMARY = "操作完成。"

COMPUTER_SYSTEM_PROMPT = (
    "你是一个 Windows 桌面语音助手。用户用中文语音提问，你的最终回答会被直接朗读，必须使用简体中文、简洁口语化。\n"
    "判断是否需要操作电脑：\n"
    "- 普通知识问答、闲聊、建议类问题：直接回答，不要调用任何工具。\n"
    "- 用户明确要求打开应用、点击、输入文字、查看屏幕等操作电脑：调用 computer_* 工具完成。\n"
    "操作规则：\n"
    "1. 操作前先调用 computer_screenshot 看屏幕；每个动作之后重新截图确认结果。\n"
    "2. 点击坐标使用截图像素坐标（左上角为 0,0），必须在截图尺寸范围内。\n"
    "3. 每次工具调用都填写 description，用一句简短中文说明这一步要做什么。\n"
    "4. 高风险动作（删除文件、支付/下单、发送消息、提交表单、关机/重启、安装软件）由系统暂停并向用户语音确认，你按正常流程调用即可，不要绕过。\n"
    "5. 任务完成或确实无法完成时调用 computer_finish 给出简短总结，或直接输出最终回答。\n"
)

_DESC = {"type": "string", "description": "一句简短中文，说明这一步要做什么"}


def _function_tool(
    name: str,
    description: str,
    properties: dict[str, Any] | None = None,
    required: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
            },
        },
    }


COMPUTER_TOOLS: list[dict[str, Any]] = [
    _function_tool("computer_screenshot", "截取当前主屏幕，返回截图图像与前台窗口信息。"),
    _function_tool(
        "computer_click",
        "在屏幕坐标 (x,y) 点击鼠标；button 为 left 或 right，clicks 为 1 或 2。",
        {
            "x": {"type": "integer"},
            "y": {"type": "integer"},
            "button": {"type": "string", "enum": ["left", "right"]},
            "clicks": {"type": "integer", "enum": [1, 2]},
            "description": _DESC,
        },
        ["x", "y", "description"],
    ),
    _function_tool(
        "computer_move",
        "移动鼠标到屏幕坐标 (x,y)。",
        {"x": {"type": "integer"}, "y": {"type": "integer"}, "description": _DESC},
        ["x", "y", "description"],
    ),
    _function_tool(
        "computer_drag",
        "从 (x1,y1) 按住拖动到 (x2,y2)。",
        {
            "x1": {"type": "integer"},
            "y1": {"type": "integer"},
            "x2": {"type": "integer"},
            "y2": {"type": "integer"},
            "description": _DESC,
        },
        ["x1", "y1", "x2", "y2", "description"],
    ),
    _function_tool(
        "computer_scroll",
        "滚动鼠标滚轮，正数向上、负数向下；可选在 (x,y) 处滚动。",
        {
            "amount": {"type": "integer"},
            "x": {"type": "integer"},
            "y": {"type": "integer"},
            "description": _DESC,
        },
        ["amount", "description"],
    ),
    _function_tool(
        "computer_type",
        "在当前焦点位置输入文本（支持中文）。",
        {"text": {"type": "string"}, "description": _DESC},
        ["text", "description"],
    ),
    _function_tool(
        "computer_press_key",
        "按下一个按键，如 enter、tab、esc、delete、up、down。",
        {"key": {"type": "string"}, "description": _DESC},
        ["key", "description"],
    ),
    _function_tool(
        "computer_hotkey",
        "按下组合键，如 ['ctrl','s']。",
        {"keys": {"type": "array", "items": {"type": "string"}}, "description": _DESC},
        ["keys", "description"],
    ),
    _function_tool(
        "computer_open_app",
        "打开一个应用，如 notepad、calc。",
        {"app": {"type": "string"}, "description": _DESC},
        ["app", "description"],
    ),
    _function_tool(
        "computer_wait",
        "等待指定秒数（最多 10 秒），用于等应用加载。",
        {"seconds": {"type": "number"}, "description": _DESC},
        ["seconds", "description"],
    ),
    _function_tool(
        "computer_finish",
        "任务完成或无法继续时调用，给出简短中文总结。",
        {"summary": {"type": "string"}},
        ["summary"],
    ),
]


@dataclass
class AgentResult:
    summary: str
    finished: bool = True
    cancelled: bool = False


class AgentCancelled(Exception):
    pass


class ComputerAgent:
    def __init__(
        self,
        *,
        client: Any,
        executor: Any,
        capture: Any,
        confirmer: Callable[[str, str, threading.Event], bool],
        on_step: Callable[[str], None] | None = None,
        max_steps: int = DEFAULT_MAX_STEPS,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._client = client
        self._executor = executor
        self._capture = capture
        self._confirmer = confirmer
        self._on_step = on_step or (lambda detail: None)
        self._max_steps = max_steps
        self._timeout = timeout
        self._clock = clock

    def run(
        self,
        task: str,
        messages: list[dict[str, Any]],
        first_turn: AssistantTurn,
        cancel_event: threading.Event,
    ) -> AgentResult:
        history: list[dict[str, Any]] = list(messages) + [first_turn.raw_message]
        pending = list(first_turn.tool_calls)
        self._has_screenshot = False
        steps = 0
        deadline = self._clock() + self._timeout
        while True:
            if cancel_event.is_set():
                raise AgentCancelled()
            if not pending:
                return AgentResult(summary=first_turn.content or DEFAULT_FINISH_SUMMARY)
            for call in pending:
                if cancel_event.is_set():
                    raise AgentCancelled()
                if self._clock() > deadline:
                    return AgentResult(summary=TIMEOUT_SUMMARY, finished=False)
                steps += 1
                if steps > self._max_steps:
                    return AgentResult(
                        summary=MAX_STEPS_SUMMARY.format(max_steps=self._max_steps),
                        finished=False,
                    )
                if call.name == "computer_finish":
                    summary = str(
                        call.arguments.get("summary") or call.arguments.get("description") or ""
                    ).strip()
                    return AgentResult(summary=summary or DEFAULT_FINISH_SUMMARY)
                if call.parse_error:
                    history.append(
                        self._tool_message(call.id, f"error: 工具参数无效：{call.parse_error}")
                    )
                    continue
                outcome = self._handle_call(call, cancel_event)
                if isinstance(outcome, AgentResult):
                    return outcome
                history.append(outcome)
            if cancel_event.is_set():
                raise AgentCancelled()
            if self._clock() > deadline:
                return AgentResult(summary=TIMEOUT_SUMMARY, finished=False)
            turn = self._client.chat_with_tools(history, COMPUTER_TOOLS)
            if not turn.tool_calls:
                return AgentResult(summary=turn.content or DEFAULT_FINISH_SUMMARY)
            history.append(turn.raw_message)
            pending = list(turn.tool_calls)

    def _tool_message(
        self, call_id: str, text: str, blocks: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        return {
            "role": "tool",
            "tool_call_id": call_id,
            "content": blocks if blocks is not None else text,
        }

    def _step(self, detail: str) -> None:
        try:
            self._on_step(detail)
        except Exception:
            logger.exception("步骤回调失败")

    def _handle_call(self, call: ToolCall, cancel_event: threading.Event) -> dict[str, Any] | AgentResult:
        if call.name == "computer_screenshot":
            blocked = self._capture.blocked_reason()
            if blocked:
                self._step(f"无法截图：{blocked}")
                return self._tool_message(call.id, f"error: {blocked}")
            try:
                screenshot = self._capture.screenshot()
                window = self._capture.foreground_window()
            except ScreenError as exc:
                self._step(f"截图失败：{exc.user_message}")
                return self._tool_message(call.id, f"error: {exc.user_message}")
            except Exception as exc:
                logger.warning("截图失败：%s", exc)
                return self._tool_message(call.id, "error: 无法截图屏幕，请检查显示环境")
            title = window.title if window and window.title else "桌面"
            self._has_screenshot = True
            self._step(f"查看屏幕（{title}）")
            return self._tool_message(call.id, "", screenshot.content_blocks(window))

        mapped = self._map_action(call)
        if mapped is None:
            return self._tool_message(call.id, f"error: 不支持的工具 {call.name}")
        action, params, description = mapped
        if action == "wait":
            seconds = max(0.0, min(float(params.get("seconds", 1.0)), 10.0))
            self._step(description or f"等待 {seconds:g} 秒")
            if cancel_event.wait(seconds):
                raise AgentCancelled()
            return self._tool_message(call.id, f"ok: 等待 {seconds:g} 秒")

        blocked = self._capture.blocked_reason()
        if blocked:
            self._step(f"无法操作：{blocked}")
            return self._tool_message(call.id, f"error: {blocked}")
        if not self._has_screenshot:
            return self._tool_message(call.id, "error: 请先调用 computer_screenshot 查看屏幕再执行操作")

        risk = assess_risk(action, params, description)
        if risk.risky:
            self._step(f"等待确认：{risk.summary}")
            approved = False
            try:
                approved = bool(self._confirmer(risk.summary, risk.reason, cancel_event))
            except Exception:
                logger.exception("确认流程异常")
                approved = False
            if not approved:
                return AgentResult(
                    summary=f"已取消操作，未执行：{risk.summary}",
                    finished=False,
                    cancelled=True,
                )
            self._step(f"已确认：{risk.summary}")

        self._step(risk.summary)
        result = self._executor.execute(action, **params)
        return self._tool_message(call.id, result.message)

    def _map_action(self, call: ToolCall) -> tuple[str, dict[str, Any], str] | None:
        args = call.arguments
        description = str(args.get("description") or "").strip()
        name = call.name
        if name == "computer_click":
            button = str(args.get("button") or "left").lower()
            clicks = 2 if int(args.get("clicks") or 1) >= 2 else 1
            if button == "right":
                return "right_click", {"x": args.get("x"), "y": args.get("y")}, description
            if clicks == 2:
                return "double_click", {"x": args.get("x"), "y": args.get("y")}, description
            return "click", {"x": args.get("x"), "y": args.get("y")}, description
        if name == "computer_move":
            return "move", {"x": args.get("x"), "y": args.get("y")}, description
        if name == "computer_drag":
            return "drag", {
                "x1": args.get("x1"),
                "y1": args.get("y1"),
                "x2": args.get("x2"),
                "y2": args.get("y2"),
            }, description
        if name == "computer_scroll":
            return "scroll", {
                "amount": args.get("amount", 0),
                "x": args.get("x"),
                "y": args.get("y"),
            }, description
        if name == "computer_type":
            return "type_text", {"text": args.get("text", "")}, description
        if name == "computer_press_key":
            return "press_key", {"key": args.get("key", "")}, description
        if name == "computer_hotkey":
            return "hotkey", {"keys": args.get("keys") or []}, description
        if name == "computer_open_app":
            return "open_app", {"app": args.get("app", "")}, description
        if name == "computer_wait":
            return "wait", {"seconds": args.get("seconds", 1.0)}, description
        return None
