import pytest

from voice_assistant.executor import Executor
from voice_assistant.safety import assess_risk, is_confirmation
from voice_assistant.screen import ScreenCapture, encode_data_url
from tests.m2_helpers import PNG_STUB, RecordingBackend


@pytest.mark.parametrize(
    ("action", "params", "description", "expected"),
    [
        ("click", {"x": 10, "y": 20}, "点击记事本编辑区", False),
        ("click", {"x": 10, "y": 20}, "点击发送按钮", True),
        ("type_text", {"text": "今天的待办：买菜"}, "输入待办", False),
        ("type_text", {"text": "rm -rf /"}, "清理目录", True),
        ("type_text", {"text": "shutdown /s /t 0"}, "输入命令", True),
        ("hotkey", {"keys": ["shift", "delete"]}, "永久删除选中文件", True),
        ("open_app", {"app": "notepad"}, "打开记事本", False),
        ("open_app", {"app": "regedit"}, "打开注册表", True),
        ("scroll", {"amount": -3}, "向下滚动", False),
        ("click", {"x": 10, "y": 20}, "单击删除按钮", True),
        ("click", {"x": 10, "y": 20}, "点击确认支付", True),
    ],
)
def test_assess_risk_classification(action, params, description, expected):
    result = assess_risk(action, params, description)
    assert result.risky is expected
    if expected:
        assert result.reason
    assert result.summary == description


def test_risk_summary_falls_back_to_action_when_no_description():
    result = assess_risk("type_text", {"text": "hello"}, "")
    assert result.risky is False
    assert "hello" in result.summary


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("确认", True),
        ("确认。", True),
        ("确认执行", True),
        ("确定", True),
        ("可以", True),
        ("好的", True),
        ("OK", True),
        ("继续", True),
        ("取消", False),
        ("不要删除", False),
        ("确认取消", False),
        ("不行", False),
        ("停", False),
        ("", False),
        ("   ", False),
        ("你可以帮我查天气吗", False),
        ("不对", False),
    ],
)
def test_is_confirmation_phrases(text, expected):
    assert is_confirmation(text) is expected


def test_executor_supports_all_actions_and_validates_bounds():
    backend = RecordingBackend()
    executor = Executor(backend=backend, bounds=(1920, 1080))

    assert executor.execute("move", x=10, y=20).ok
    assert executor.execute("click", x=11, y=21).ok
    assert executor.execute("double_click", x=12, y=22).ok
    assert executor.execute("right_click", x=13, y=23).ok
    assert executor.execute("drag", x1=1, y1=2, x2=30, y2=40).ok
    assert executor.execute("scroll", amount=-3).ok
    assert executor.execute("scroll", amount=2, x=5, y=6).ok
    assert executor.execute("type_text", text="今天的待办").ok
    assert executor.execute("press_key", key="enter").ok
    assert executor.execute("hotkey", keys=["ctrl", "s"]).ok
    assert executor.execute("open_app", app="notepad").ok
    assert executor.execute("wait", seconds=0.01).ok

    names = [call[0] for call in backend.calls]
    assert names == [
        "move",
        "click",
        "click",
        "click",
        "drag",
        "scroll",
        "scroll",
        "type_text",
        "press_key",
        "hotkey",
        "open_app",
        "wait",
    ]
    assert backend.calls[2][2]["clicks"] == 2
    assert backend.calls[3][2]["button"] == "right"
    assert backend.calls[7][1] == ("今天的待办",)


def test_executor_rejects_out_of_bounds_and_invalid_actions():
    backend = RecordingBackend()
    executor = Executor(backend=backend, bounds=(1920, 1080))

    bad_click = executor.execute("click", x=1920, y=10)
    assert not bad_click.ok
    assert "超出屏幕范围" in bad_click.message
    bad_negative = executor.execute("click", x=-1, y=10)
    assert not bad_negative.ok and "超出屏幕范围" in bad_negative.message
    bad_drag = executor.execute("drag", x1=1, y1=1, x2=2000, y2=5)
    assert not bad_drag.ok and "超出屏幕范围" in bad_drag.message
    bad_scroll = executor.execute("scroll", amount=0)
    assert not bad_scroll.ok
    bad_text = executor.execute("type_text", text="")
    assert not bad_text.ok
    bad_action = executor.execute("fly", x=1)
    assert not bad_action.ok and "不支持的动作" in bad_action.message
    assert backend.calls == []


def test_executor_wraps_backend_failure_as_readable_result():
    backend = RecordingBackend()
    backend.fail = "click"
    executor = Executor(backend=backend, bounds=(1920, 1080))
    result = executor.execute("click", x=10, y=20)
    assert not result.ok
    assert "执行 click 失败" in result.message


def test_screen_capture_with_injected_grabber_and_block_check():
    capture = ScreenCapture(
        grabber=lambda: (1920, 1080, PNG_STUB),
        block_check=lambda: "检测到 UAC 提示窗口",
        size_provider=lambda: (1920, 1080),
    )
    assert capture.monitor_size() == (1920, 1080)
    assert capture.blocked_reason() == "检测到 UAC 提示窗口"
    shot = capture.screenshot()
    assert (shot.width, shot.height) == (1920, 1080)
    assert shot.data_url.startswith("data:image/png;base64,")
    blocks = shot.content_blocks()
    assert blocks[0]["type"] == "text" and "1920x1080" in blocks[0]["text"]
    assert blocks[1]["image_url"]["url"] == shot.data_url


def test_screen_capture_grabber_failure_raises_screen_error():
    from voice_assistant.screen import ScreenError

    class BrokenCapture(ScreenCapture):
        def __init__(self):
            super().__init__(grabber=self._broken, block_check=lambda: None)

        @staticmethod
        def _broken():
            raise RuntimeError("grab failed")

    with pytest.raises(ScreenError) as exc_info:
        BrokenCapture().screenshot()
    assert exc_info.value.user_message == "无法截图屏幕，请检查显示环境"


def test_encode_data_url_prefix():
    assert encode_data_url(b"abc") == "data:image/png;base64,YWJj"
