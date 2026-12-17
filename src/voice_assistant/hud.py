"""底部深色悬浮胶囊 HUD：六状态展示、不抢焦点。"""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from . import theme
from .models import (
    STATE_ACTING,
    STATE_ERROR,
    STATE_IDLE,
    STATE_RECOGNIZING,
    STATE_RECORDING,
    STATE_SPEAKING,
    STATE_THINKING,
    HudUpdate,
)


class WaveBars(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(60, 22)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(theme.WAVE_TICK_MS)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.55
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0, QColor(theme.ACCENT_CYAN))
        gradient.setColorAt(1, QColor(theme.ACCENT_INDIGO))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        bars = 7
        gap = 3
        bar_width = 3.0
        total = bars * bar_width + (bars - 1) * gap
        x0 = (self.width() - total) / 2
        for index in range(bars):
            factor = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(self._phase + index * 0.9))
            height = max(4.0, 20.0 * factor)
            x = x0 + index * (bar_width + gap)
            painter.drawRoundedRect(QRectF(x, (22 - height) / 2, bar_width, height), 1.5, 1.5)
        painter.end()


class Spinner(QWidget):
    def __init__(self, color: str = theme.ACCENT_CYAN, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self._color = color
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(theme.SPINNER_TICK_MS)
        self._timer.timeout.connect(self._tick)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(2, 2, 12, 12)
        background = QPen(QColor(255, 255, 255, 46), 2)
        painter.setPen(background)
        painter.drawEllipse(rect)
        arc = QPen(QColor(self._color), 2)
        arc.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc)
        painter.drawArc(rect, -self._angle * 16, 100 * 16)
        painter.end()


class HudWindow(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        font = QFont()
        font.setFamilies(theme.FONT_FAMILIES)
        font.setPointSize(10)
        self.setFont(font)
        self._state = STATE_IDLE
        self._elapsed = 0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick_timer)
        self._build_ui()
        self.apply_update(HudUpdate(state=STATE_IDLE))

    @property
    def state(self) -> str:
        return self._state

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(theme.HUD_GAP)
        root.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._pill = QFrame(self)
        self._pill.setObjectName("hudPill")
        pill_layout = QHBoxLayout(self._pill)
        pill_layout.setContentsMargins(
            theme.PADDING_PILL_H, theme.PADDING_PILL_V, theme.PADDING_PILL_H, theme.PADDING_PILL_V
        )
        pill_layout.setSpacing(theme.SPACING_PILL_GAP)
        pill_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self._dot = QLabel(self._pill)
        self._dot.setObjectName("hudDot")
        self._dot.setFixedSize(10, 10)

        self._wave = WaveBars(self._pill)
        self._wave.setObjectName("hudWave")

        self._spinner = Spinner(parent=self._pill)
        self._spinner.setObjectName("hudSpinner")

        self._label = QLabel(self._pill)
        self._label.setObjectName("hudLabel")
        self._label.setTextFormat(Qt.TextFormat.PlainText)

        self._timer_label = QLabel(self._pill)
        self._timer_label.setObjectName("hudTimer")
        self._timer_label.setText("0:00")

        self._kbd = QLabel(self._pill)
        self._kbd.setObjectName("hudKbd")
        self._kbd.setTextFormat(Qt.TextFormat.PlainText)

        for widget in (self._dot, self._wave, self._spinner, self._label, self._timer_label, self._kbd):
            pill_layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)

        self._sub = QLabel(self)
        self._sub.setObjectName("hudSub")
        self._sub.setTextFormat(Qt.TextFormat.PlainText)
        self._sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._answer_card = QFrame(self)
        self._answer_card.setObjectName("hudAnswerCard")
        self._answer_card.setMaximumWidth(theme.HUD_MAX_WIDTH)
        card_layout = QVBoxLayout(self._answer_card)
        card_layout.setContentsMargins(
            theme.PADDING_CARD_H, theme.PADDING_CARD_V, theme.PADDING_CARD_H, theme.PADDING_CARD_V - 2
        )
        card_layout.setSpacing(0)

        speak_row = QHBoxLayout()
        speak_row.setSpacing(8)
        self._speak_dot = QLabel(self._answer_card)
        self._speak_dot.setFixedSize(10, 10)
        self._speak_title = QLabel("正在朗读…", self._answer_card)
        self._speak_title.setObjectName("hudSpeakTitle")
        self._speak_hint = QLabel("· 再按热键可打断", self._answer_card)
        self._speak_hint.setObjectName("hudSpeakHint")
        speak_row.addWidget(self._speak_dot)
        speak_row.addWidget(self._speak_title)
        speak_row.addWidget(self._speak_hint)
        speak_row.addStretch(1)
        card_layout.addLayout(speak_row)
        card_layout.addSpacing(10)

        quote_row = QHBoxLayout()
        quote_row.setSpacing(8)
        quote_tag = QLabel("你", self._answer_card)
        quote_tag.setObjectName("hudQuoteTag")
        self._quote = QLabel(self._answer_card)
        self._quote.setObjectName("hudQuote")
        self._quote.setTextFormat(Qt.TextFormat.PlainText)
        self._quote.setWordWrap(True)
        quote_row.addWidget(quote_tag, 0, Qt.AlignmentFlag.AlignTop)
        quote_row.addWidget(self._quote, 1)
        card_layout.addLayout(quote_row)
        card_layout.addSpacing(10)

        self._answer = QLabel(self._answer_card)
        self._answer.setObjectName("hudAnswer")
        self._answer.setTextFormat(Qt.TextFormat.PlainText)
        self._answer.setWordWrap(True)
        card_layout.addWidget(self._answer)
        card_layout.addSpacing(14)

        foot_row = QHBoxLayout()
        foot_row.setSpacing(12)
        foot_left = QLabel("回答来自 deepseek-flash", self._answer_card)
        foot_left.setObjectName("hudFootLeft")
        foot_kbd = QLabel("Ctrl + Shift + Space 按住说话", self._answer_card)
        foot_kbd.setObjectName("hudFootKbd")
        foot_row.addWidget(foot_left)
        foot_row.addStretch(1)
        foot_row.addWidget(foot_kbd)
        card_layout.addLayout(foot_row)

        root.addWidget(self._pill, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addWidget(self._sub, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addWidget(self._answer_card, 0, Qt.AlignmentFlag.AlignHCenter)

    def apply_update(self, update: HudUpdate) -> None:
        previous_state = self._state
        self._state = update.state
        if update.state == STATE_RECORDING and previous_state != STATE_RECORDING:
            self._elapsed = 0
            self._timer_label.setText("0:00")
            self._timer.start()
        elif update.state != STATE_RECORDING:
            self._timer.stop()

        pill_state = update.state if update.state != STATE_SPEAKING else STATE_IDLE
        self._pill.setVisible(update.state != STATE_SPEAKING)
        self._answer_card.setVisible(update.state == STATE_SPEAKING)
        self._wave.stop()
        self._spinner.stop()

        show_dot = update.state in (STATE_IDLE, STATE_ERROR)
        show_wave = update.state == STATE_RECORDING
        show_spinner = update.state in (STATE_RECOGNIZING, STATE_THINKING, STATE_ACTING)
        show_timer = update.state == STATE_RECORDING
        show_sub = (
            (update.state == STATE_THINKING and bool(update.transcript))
            or (update.state == STATE_ERROR and bool(update.hint))
            or (update.state == STATE_ACTING and bool(update.detail))
        )

        self._dot.setVisible(show_dot)
        self._wave.setVisible(show_wave)
        self._spinner.setVisible(show_spinner)
        self._timer_label.setVisible(show_timer)
        self._sub.setVisible(show_sub)
        if show_wave:
            self._wave.start()
        if show_spinner:
            spinner_color = theme.ACCENT_INDIGO_SOFT if update.state in (STATE_THINKING, STATE_ACTING) else theme.ACCENT_CYAN
            self._spinner.set_color(spinner_color)
            self._spinner.start()

        if update.state == STATE_IDLE:
            label, kbd = "按住热键说话", "Ctrl + Shift + Space"
        elif update.state == STATE_RECORDING:
            label, kbd = "正在听…", "松开结束"
        elif update.state == STATE_RECOGNIZING:
            label, kbd = "正在识别…", ""
        elif update.state == STATE_THINKING:
            label, kbd = "正在思考…", ""
        elif update.state == STATE_ACTING:
            label, kbd = "正在操作…", update.hint
        elif update.state == STATE_ERROR:
            label, kbd = update.message or "出错了", ""
        else:
            label, kbd = "", ""

        if update.state != STATE_SPEAKING:
            self._label.setText(label)
            self._kbd.setText(kbd)
            self._kbd.setVisible(bool(kbd))
        if show_sub:
            if update.state == STATE_ERROR:
                sub_text = update.hint
            elif update.state == STATE_ACTING:
                sub_text = update.detail
            else:
                sub_text = update.transcript
            self._sub.setText(sub_text)
            self._sub.setMaximumWidth(theme.HUD_MAX_WIDTH)
            self._sub.setWordWrap(update.state in (STATE_ERROR, STATE_ACTING))
        if update.state == STATE_SPEAKING:
            self._quote.setText(update.transcript)
            self._answer.setText(update.answer)

        self._apply_styles(pill_state)
        self._relayout()

    def _apply_styles(self, state: str) -> None:
        if state == STATE_RECORDING:
            pill_bg, pill_border = theme.BG_PILL, theme.BORDER_RECORDING
        elif state == STATE_THINKING or state == STATE_ACTING:
            pill_bg, pill_border = theme.BG_PILL, theme.BORDER_THINKING
        elif state == STATE_ERROR:
            pill_bg, pill_border = theme.BG_ERROR, theme.BORDER_ERROR
        else:
            pill_bg, pill_border = theme.BG_PILL, theme.BORDER_DEFAULT
        self._pill.setStyleSheet(
            f"QFrame#hudPill {{ background: {pill_bg}; border: 1px solid {pill_border};"
            f" border-radius: {theme.RADIUS_PILL}px; }}"
        )
        dot_color = theme.ERROR if state == STATE_ERROR else theme.ACCENT_CYAN
        self._dot.setStyleSheet(f"background: {dot_color}; border-radius: 5px;")
        label_color = theme.TEXT_ERROR if state == STATE_ERROR else theme.TEXT_LABEL
        self._label.setStyleSheet(
            f"color: {label_color}; font-size: {theme.FONT_LABEL_PX}px; background: transparent; border: none;"
        )
        self._timer_label.setStyleSheet(
            f"color: {theme.ACCENT_CYAN}; font-size: {theme.FONT_TIMER_PX}px; background: transparent; border: none;"
        )
        if state == STATE_ERROR:
            kbd_color, kbd_border = theme.TEXT_ERROR_HINT, theme.BORDER_KBD_ERROR
        else:
            kbd_color, kbd_border = theme.TEXT_KBD, theme.BORDER_KBD
        self._kbd.setStyleSheet(
            f"color: {kbd_color}; font-size: {theme.FONT_KBD_PX}px; background: {theme.BG_KBD};"
            f" border: 1px solid {kbd_border}; border-radius: {theme.RADIUS_KBD}px; padding: 3px 8px;"
        )
        if state == STATE_ERROR:
            sub_color, sub_border = theme.TEXT_ERROR_HINT, theme.BORDER_KBD_ERROR
        else:
            sub_color, sub_border = "rgba(232, 238, 252, 0.52)", theme.BORDER_SUB
        self._sub.setStyleSheet(
            f"color: {sub_color}; font-size: {theme.FONT_HINT_PX}px; background: {theme.BG_SUB};"
            f" border: 1px solid {sub_border}; border-radius: {theme.RADIUS_SUB}px; padding: 8px 16px;"
        )
        self._answer_card.setStyleSheet(
            f"QFrame#hudAnswerCard {{ background: {theme.BG_CARD}; border: 1px solid {theme.BORDER_DEFAULT};"
            f" border-radius: {theme.RADIUS_CARD}px; }}"
        )
        self._speak_dot.setStyleSheet(f"background: {theme.SUCCESS}; border-radius: 5px;")
        self._speak_title.setStyleSheet(
            f"color: {theme.TEXT_SPEAKING}; font-size: {theme.FONT_HINT_PX}px; background: transparent; border: none;"
        )
        self._speak_hint.setStyleSheet(
            f"color: {theme.TEXT_HINT}; font-size: {theme.FONT_HINT_PX}px; background: transparent; border: none;"
        )
        self._quote.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_QUOTE_PX}px; background: transparent; border: none;"
        )
        self._answer.setStyleSheet(
            f"color: {theme.TEXT_PRIMARY}; font-size: {theme.FONT_ANSWER_PX}px; background: transparent; border: none;"
        )
        foot_left = self._answer_card.findChild(QLabel, "hudFootLeft")
        if foot_left is not None:
            foot_left.setStyleSheet(
                f"color: {theme.TEXT_HINT}; font-size: {theme.FONT_KBD_PX}px; background: transparent; border: none;"
            )
        foot_kbd = self._answer_card.findChild(QLabel, "hudFootKbd")
        if foot_kbd is not None:
            foot_kbd.setStyleSheet(
                f"color: {theme.TEXT_KBD}; font-size: {theme.FONT_KBD_PX}px; background: {theme.BG_KBD};"
                f" border: 1px solid {theme.BORDER_KBD}; border-radius: {theme.RADIUS_KBD}px; padding: 3px 8px;"
            )
        self._answer_card.findChildren(QLabel, "hudQuoteTag")[0].setStyleSheet(
            f"color: {theme.ACCENT_CYAN}; font-size: {theme.FONT_TAG_PX}px; background: transparent;"
            " border: none; font-weight: 600;"
        )

    def _relayout(self) -> None:
        self._pill.adjustSize()
        self._answer_card.adjustSize()
        self.layout().activate()
        self.adjustSize()
        self._reposition()
        QTimer.singleShot(0, self._reposition)

    def _reposition(self) -> None:
        if not self.isVisible():
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        x = area.x() + (area.width() - self.width()) // 2
        y = area.y() + area.height() - self.height() - theme.HUD_BOTTOM_OFFSET
        self.move(x, max(area.y(), y))

    def _tick_timer(self) -> None:
        self._elapsed += 1
        self._timer_label.setText(f"{self._elapsed // 60}:{self._elapsed % 60:02d}")
