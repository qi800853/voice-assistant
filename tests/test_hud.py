from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel

from voice_assistant.hud import HudWindow, Spinner, WaveBars
from voice_assistant.models import (
    STATE_ACTING,
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECOGNIZING,
    STATE_RECORDING,
    STATE_SPEAKING,
    STATE_THINKING,
    HudUpdate,
)


def _hud(qapp) -> HudWindow:
    hud = HudWindow()
    hud.show()
    qapp.processEvents()
    return hud


def test_hud_window_flags_do_not_steal_focus(qapp):
    hud = _hud(qapp)
    flags = hud.windowFlags()
    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.Tool
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.WindowTransparentForInput
    assert hud.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert hud.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    hud.close()


def test_hud_renders_all_states(qapp):
    hud = _hud(qapp)
    pill = hud.findChild(QFrame, "hudPill")
    answer_card = hud.findChild(QFrame, "hudAnswerCard")
    label = hud.findChild(QLabel, "hudLabel")
    kbd = hud.findChild(QLabel, "hudKbd")
    sub = hud.findChild(QLabel, "hudSub")
    answer = hud.findChild(QLabel, "hudAnswer")
    quote = hud.findChild(QLabel, "hudQuote")
    wave = hud.findChild(WaveBars, "hudWave")
    spinner = hud.findChild(Spinner, "hudSpinner")

    hud.apply_update(HudUpdate(state=STATE_IDLE))
    assert hud.state == STATE_IDLE
    assert pill.isVisible() and not answer_card.isVisible()
    assert label.text() == "按住热键说话"
    assert kbd.text() == "Ctrl + Shift + Space" and kbd.isVisible()
    assert not wave.isVisible() and not spinner.isVisible()

    hud.apply_update(HudUpdate(state=STATE_RECORDING))
    assert hud.state == STATE_RECORDING
    assert label.text() == "正在听…"
    assert kbd.text() == "松开结束"
    assert wave.isVisible() and not spinner.isVisible()

    hud.apply_update(HudUpdate(state=STATE_RECOGNIZING))
    assert label.text() == "正在识别…"
    assert spinner.isVisible() and not wave.isVisible()
    assert not kbd.isVisible()

    hud.apply_update(HudUpdate(state=STATE_THINKING, transcript="明天天气怎么样"))
    assert label.text() == "正在思考…"
    assert sub.isVisible() and sub.text() == "明天天气怎么样"
    assert spinner.isVisible()

    hud.apply_update(HudUpdate(state=STATE_ACTING))
    assert label.text() == "正在操作…"

    hud.apply_update(HudUpdate(state=STATE_SPEAKING, transcript="明天天气怎么样", answer="明天晴。"))
    assert answer_card.isVisible() and not pill.isVisible()
    assert quote.text() == "明天天气怎么样"
    assert answer.text() == "明天晴。"

    hud.apply_update(HudUpdate(state=STATE_ERROR, message="未配置 DeepSeek API Key", hint="在 .env 中设置 DEEPSEEK_API_KEY"))
    assert pill.isVisible() and not answer_card.isVisible()
    assert label.text() == "未配置 DeepSeek API Key"
    assert not kbd.isVisible()
    assert sub.isVisible() and sub.text() == "在 .env 中设置 DEEPSEEK_API_KEY"
    hud.close()


def test_hud_stays_bottom_centered(qapp):
    hud = _hud(qapp)
    hud.apply_update(HudUpdate(state=STATE_SPEAKING, transcript="问", answer="这是一段比较长的回答，用来检查胶囊悬浮在底部居中且不会超出屏幕。"))
    qapp.processEvents()
    screen = qapp.primaryScreen().availableGeometry()
    center_x = hud.x() + hud.width() // 2
    assert abs(center_x - (screen.x() + screen.width() // 2)) <= 2
    assert hud.y() + hud.height() <= screen.y() + screen.height()
    assert hud.y() > screen.y() + screen.height() // 2
    hud.close()
