"""设置窗（方案 A · 深色单列）：可录制热键、音色、音效音量、DPAPI Key 与开机自启。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QFocusEvent, QFont, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .config import VOICE_OPTIONS
from .hotkey_config import HotkeyConfigError, format_hotkey, normalize_hotkey

VOICE_LABELS = {
    "stella": "stella · 海星（女声）",
    "tide": "tide · 暗潮（男声）",
}

KEY_HINT_BY_SOURCE = {
    "env": "当前由环境变量 DEEPSEEK_API_KEY 提供，环境变量优先于此设置",
    "config": "已保存在本机并使用 Windows DPAPI 加密，仅当前 Windows 用户可解密",
    "env_file": "当前来自项目 .env；在此填入新 Key 保存后将优先生效",
    None: "保存到当前用户配置，使用 Windows DPAPI 加密，仅当前 Windows 用户可解密",
}

PLACEHOLDER_BY_SOURCE = {
    "env": "环境变量已配置，留空保持不变",
    "config": "已配置，留空保持不变",
    "env_file": "已配置，留空保持不变",
    None: "sk-...",
}


@dataclass(frozen=True)
class SettingsFormData:
    api_key: str | None
    voice_id: str
    effect_volume: int
    hotkey: str
    autostart: bool


def qt_key_to_hotkey(key: int, modifiers: Qt.KeyboardModifier) -> str | None:
    if int(key) in (
        int(Qt.Key.Key_Control),
        int(Qt.Key.Key_Shift),
        int(Qt.Key.Key_Alt),
        int(Qt.Key.Key_Meta),
    ):
        return None
    parts: list[str] = []
    if modifiers & Qt.KeyboardModifier.ControlModifier:
        parts.append("ctrl")
    if modifiers & Qt.KeyboardModifier.AltModifier:
        parts.append("alt")
    if modifiers & Qt.KeyboardModifier.ShiftModifier:
        parts.append("shift")
    key_int = int(key)
    mapping: dict[int, str] = {
        int(Qt.Key.Key_Space): "space",
        int(Qt.Key.Key_Tab): "tab",
        int(Qt.Key.Key_Return): "enter",
        int(Qt.Key.Key_Enter): "enter",
        int(Qt.Key.Key_Backspace): "backspace",
        int(Qt.Key.Key_Delete): "delete",
        int(Qt.Key.Key_Escape): "esc",
        int(Qt.Key.Key_Up): "up",
        int(Qt.Key.Key_Down): "down",
        int(Qt.Key.Key_Left): "left",
        int(Qt.Key.Key_Right): "right",
        int(Qt.Key.Key_Home): "home",
        int(Qt.Key.Key_End): "end",
        int(Qt.Key.Key_PageUp): "pageup",
        int(Qt.Key.Key_PageDown): "pagedown",
        int(Qt.Key.Key_Insert): "insert",
    }
    for index in range(1, 13):
        mapping[int(getattr(Qt.Key, f"Key_F{index}"))] = f"f{index}"
    main_key: str
    if key_int in mapping:
        main_key = mapping[key_int]
    elif int(Qt.Key.Key_A) <= key_int <= int(Qt.Key.Key_Z):
        main_key = chr(key_int).lower()
    elif int(Qt.Key.Key_0) <= key_int <= int(Qt.Key.Key_9):
        main_key = chr(key_int)
    else:
        raise HotkeyConfigError("不支持的按键")
    return normalize_hotkey("+".join(parts + [main_key]))


class HotkeyRecorderEdit(QLineEdit):
    invalid = Signal(str)
    cancelled = Signal()

    def __init__(self, hotkey: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, False)
        self.setInputMethodHints(Qt.InputMethodHint.ImhNone)
        self._hotkey = normalize_hotkey(hotkey)
        self._recording = False
        self._display()

    @property
    def hotkey(self) -> str:
        return self._hotkey

    @property
    def recording(self) -> bool:
        return self._recording

    def _display(self) -> None:
        self.setText(format_hotkey(self._hotkey))

    def _set_recording_style(self, recording: bool) -> None:
        self.setProperty("recording", "true" if recording else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def begin_recording(self) -> None:
        self._recording = True
        self.setText("请按下新的组合键…")
        self._set_recording_style(True)
        self.setFocus()

    def cancel_recording(self) -> None:
        if not self._recording:
            return
        self._recording = False
        self._display()
        self._set_recording_style(False)
        self.cancelled.emit()

    def stop_recording(self) -> None:
        if self._recording:
            self._recording = False
            self._display()
            self._set_recording_style(False)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        super().mousePressEvent(event)
        if not self._recording:
            self.begin_recording()

    def focusInEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        super().focusInEvent(event)
        if not self._recording and event.reason() in (
            Qt.FocusReason.MouseFocusReason,
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        ):
            self.begin_recording()

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and self._recording:
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not self._recording:
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.cancel_recording()
            event.accept()
            return
        try:
            combo = qt_key_to_hotkey(event.key(), event.modifiers())
        except HotkeyConfigError as exc:
            self.setText(f"无效：{exc}")
            self.invalid.emit(str(exc))
            event.accept()
            return
        if combo is None:
            self.setText("请继续按主键…")
            event.accept()
            return
        self._hotkey = combo
        self._recording = False
        self._display()
        self._set_recording_style(False)
        event.accept()


class SettingsDialog(QDialog):
    def __init__(
        self,
        *,
        effective_api_key: str | None,
        api_key_source: str | None,
        voice_id: str,
        effect_volume: int,
        hotkey: str,
        autostart_enabled: bool,
        on_test_volume: Callable[[int], None] | None = None,
        on_save: Callable[[SettingsFormData], None] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("语音助手 · 设置")
        self.setModal(True)
        self._effective_api_key = effective_api_key
        self._api_key_source = api_key_source
        self._test_handler = on_test_volume
        self._save_handler = on_save
        self._saved_form: SettingsFormData | None = None
        self._drag_offset: QPoint | None = None
        font = QFont()
        font.setFamilies(theme.FONT_FAMILIES)
        font.setPointSize(10)
        self.setFont(font)
        self._build_ui(voice_id, effect_volume, hotkey, autostart_enabled)
        self._apply_styles()
        self.adjustSize()

    @property
    def saved_form(self) -> SettingsFormData | None:
        return self._saved_form

    def _build_ui(self, voice_id: str, effect_volume: int, hotkey: str, autostart_enabled: bool) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        root = QFrame(self)
        root.setObjectName("settingsRoot")
        outer.addWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(12)

        self._title_bar = QWidget(root)
        self._title_bar.setObjectName("settingsTitleBar")
        self._title_bar.installEventFilter(self)
        title_layout = QHBoxLayout(self._title_bar)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(10)
        logo = QLabel("语", self._title_bar)
        logo.setObjectName("settingsLogo")
        logo.setFixedSize(30, 30)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("语音助手 · 设置", self._title_bar)
        title.setObjectName("settingsTitle")
        close_btn = QPushButton("×", self._title_bar)
        close_btn.setObjectName("settingsClose")
        close_btn.setFixedSize(30, 30)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        title_layout.addWidget(logo)
        title_layout.addWidget(title)
        title_layout.addStretch(1)
        title_layout.addWidget(close_btn)
        layout.addWidget(self._title_bar)

        layout.addWidget(self._section_label("账号与语音"))

        key_head = QHBoxLayout()
        key_head.setSpacing(8)
        key_head.addWidget(self._field_label("DeepSeek API Key"))
        key_head.addStretch(1)
        if self._api_key_source == "env":
            sub = self._hint_label("环境变量优先于此设置")
            key_head.addWidget(sub)
        layout.addLayout(key_head)

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self.api_key_edit = QLineEdit(root)
        self.api_key_edit.setObjectName("settingsInput")
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setFixedHeight(theme.SETTINGS_CONTROL_HEIGHT)
        self.api_key_edit.setPlaceholderText(PLACEHOLDER_BY_SOURCE.get(self._api_key_source, "sk-..."))
        self.api_key_edit.textEdited.connect(lambda _text: self._clear_error())
        self._key_chip = QLabel("DPAPI 已加密" if self._effective_api_key else "未配置", root)
        self._key_chip.setObjectName("settingsChip")
        self._key_chip.setProperty("configured", "true" if self._effective_api_key else "false")
        key_row.addWidget(self.api_key_edit, 1)
        key_row.addWidget(self._key_chip)
        layout.addLayout(key_row)
        layout.addWidget(self._hint_label(KEY_HINT_BY_SOURCE.get(self._api_key_source, KEY_HINT_BY_SOURCE[None])))

        layout.addWidget(self._field_label("朗读音色"))
        self.voice_combo = QComboBox(root)
        self.voice_combo.setObjectName("settingsInput")
        self.voice_combo.setFixedHeight(theme.SETTINGS_CONTROL_HEIGHT)
        for option in VOICE_OPTIONS:
            self.voice_combo.addItem(VOICE_LABELS.get(option, option), option)
        index = self.voice_combo.findData(voice_id)
        self.voice_combo.setCurrentIndex(index if index >= 0 else 0)
        layout.addWidget(self.voice_combo)

        volume_head = QHBoxLayout()
        volume_head.addWidget(self._field_label("音效音量"))
        volume_head.addStretch(1)
        volume_head.addWidget(self._hint_label("开始 / 结束提示音"))
        layout.addLayout(volume_head)

        volume_row = QHBoxLayout()
        volume_row.setSpacing(10)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal, root)
        self.volume_slider.setObjectName("settingsSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(max(0, min(100, int(effect_volume))))
        self.volume_label = QLabel(f"{self.volume_slider.value()}%", root)
        self.volume_label.setObjectName("settingsPct")
        self.volume_label.setFixedWidth(38)
        self.volume_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.test_button = QPushButton("试听", root)
        self.test_button.setObjectName("settingsSecondary")
        self.test_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_button.clicked.connect(self._on_test_clicked)
        self.volume_slider.valueChanged.connect(lambda value: self.volume_label.setText(f"{value}%"))
        volume_row.addWidget(self.volume_slider, 1)
        volume_row.addWidget(self.volume_label)
        volume_row.addWidget(self.test_button)
        layout.addLayout(volume_row)

        layout.addWidget(self._divider())

        layout.addWidget(self._section_label("快捷键"))
        hotkey_head = QHBoxLayout()
        hotkey_head.addWidget(self._field_label("长按说话热键"))
        hotkey_head.addStretch(1)
        hotkey_head.addWidget(self._hint_label("点击后按下新组合"))
        layout.addLayout(hotkey_head)

        self.hotkey_edit = HotkeyRecorderEdit(hotkey, root)
        self.hotkey_edit.setObjectName("settingsHotkey")
        self.hotkey_edit.setFixedHeight(theme.SETTINGS_CONTROL_HEIGHT)
        self.hotkey_edit.invalid.connect(self._show_error)
        layout.addWidget(self.hotkey_edit)
        layout.addWidget(
            self._hint_label(
                "需包含 Ctrl / Alt / Shift 中至少一个修饰键 + 一个主键；按 Esc 取消录制；与系统或其他软件冲突时可能不生效。"
            )
        )

        layout.addWidget(self._divider())

        toggle_row = QFrame(root)
        toggle_row.setObjectName("settingsToggleRow")
        toggle_layout = QHBoxLayout(toggle_row)
        toggle_layout.setContentsMargins(14, 10, 14, 10)
        toggle_layout.setSpacing(12)
        toggle_text = QVBoxLayout()
        toggle_text.setSpacing(2)
        toggle_text.addWidget(self._label("开机自动启动", "settingsFieldLabel"))
        toggle_text.addWidget(self._hint_label("登录 Windows 后自动在系统托盘运行，只允许一个实例"))
        self.autostart_checkbox = QCheckBox(toggle_row)
        self.autostart_checkbox.setObjectName("settingsCheck")
        self.autostart_checkbox.setChecked(bool(autostart_enabled))
        self.autostart_checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        toggle_layout.addLayout(toggle_text, 1)
        toggle_layout.addWidget(self.autostart_checkbox)
        layout.addWidget(toggle_row)

        self.error_label = QLabel("", root)
        self.error_label.setObjectName("settingsError")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.status_label = self._hint_label("保存后立即生效")
        self.cancel_button = QPushButton("取消", root)
        self.cancel_button.setObjectName("settingsSecondary")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.clicked.connect(self.reject)
        self.save_button = QPushButton("保存设置", root)
        self.save_button.setObjectName("settingsPrimary")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._on_save_clicked)
        footer.addWidget(self.status_label, 1)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

    def _label(self, text: str, object_name: str) -> QLabel:
        label = QLabel(text, self)
        label.setObjectName(object_name)
        return label

    def _section_label(self, text: str) -> QLabel:
        return self._label(text, "settingsSection")

    def _field_label(self, text: str) -> QLabel:
        return self._label(text, "settingsFieldLabel")

    def _hint_label(self, text: str) -> QLabel:
        label = self._label(text, "settingsHint")
        label.setWordWrap(True)
        return label

    def _divider(self) -> QFrame:
        divider = QFrame(self)
        divider.setObjectName("settingsDivider")
        divider.setFixedHeight(1)
        return divider

    def _apply_styles(self) -> None:
        t = theme
        self.setStyleSheet(
            f"""
            QFrame#settingsRoot {{ background: {t.SETTINGS_BG}; border: 1px solid {t.SETTINGS_BORDER};
                border-radius: {t.SETTINGS_RADIUS}px; }}
            QLabel#settingsLogo {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t.ACCENT_INDIGO}, stop:1 {t.ACCENT_CYAN});
                color: {t.SETTINGS_PRIMARY_TEXT}; border-radius: 9px; font-weight: 700; font-size: 14px; }}
            QLabel#settingsTitle {{ color: {t.SETTINGS_TITLE}; font-size: 15px; font-weight: 600; }}
            QLabel#settingsSection {{ color: {t.SETTINGS_SECTION}; font-size: 11px; font-weight: 600; }}
            QLabel#settingsFieldLabel {{ color: {t.SETTINGS_TITLE}; font-size: 13px; font-weight: 600; }}
            QLabel#settingsHint {{ color: rgba(232, 238, 252, 0.45); font-size: 11px; }}
            QLabel#settingsPct {{ color: {t.ACCENT_CYAN}; font-size: 12px; }}
            QLabel#settingsError {{ color: {t.SETTINGS_ERROR}; font-size: 12px; }}
            QLabel#settingsChip {{ color: {t.SETTINGS_OK}; font-size: 11px; background: {t.SETTINGS_CHIP_BG};
                border: 1px solid {t.SETTINGS_CHIP_BORDER}; border-radius: 7px; padding: 3px 8px; }}
            QLabel#settingsChip[configured="false"] {{ color: {t.SETTINGS_ERROR}; background: {t.SETTINGS_CHIP_ERROR_BG};
                border: 1px solid {t.SETTINGS_CHIP_ERROR_BORDER}; }}
            QLineEdit#settingsInput, QLineEdit#settingsHotkey, QComboBox#settingsInput {{
                background: {t.SETTINGS_INPUT_BG}; border: 1px solid {t.SETTINGS_INPUT_BORDER};
                border-radius: {t.SETTINGS_INPUT_RADIUS}px; color: {t.TEXT_PRIMARY}; font-size: 13px; padding: 0 12px; }}
            QLineEdit#settingsInput:focus, QLineEdit#settingsHotkey:focus, QComboBox#settingsInput:focus {{
                border: 1px solid {t.SETTINGS_INPUT_FOCUS}; }}
            QLineEdit#settingsHotkey[recording="true"] {{ border: 1px solid {t.SETTINGS_INPUT_FOCUS};
                background: {t.SETTINGS_ERROR_BG}; }}
            QComboBox#settingsInput::drop-down {{ border: none; width: 24px; }}
            QComboBox QAbstractItemView {{ background: #0B1224; color: {t.TEXT_BODY};
                selection-background-color: #1B2A4A; border: 1px solid {t.SETTINGS_INPUT_BORDER}; }}
            QPushButton#settingsSecondary {{ color: {t.SETTINGS_BTN_TEXT}; background: {t.SETTINGS_BTN_BG};
                border: 1px solid {t.SETTINGS_BTN_BORDER}; border-radius: 9px; padding: 7px 14px; font-size: 12px; }}
            QPushButton#settingsPrimary {{ color: {t.SETTINGS_PRIMARY_TEXT}; font-weight: 700;
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t.ACCENT_CYAN}, stop:1 {t.ACCENT_INDIGO});
                border: none; border-radius: 9px; padding: 8px 16px; font-size: 13px; }}
            QPushButton#settingsClose {{ color: rgba(232, 238, 252, 0.55); background: transparent; border: none; font-size: 16px; }}
            QFrame#settingsDivider {{ background: {t.SETTINGS_DIVIDER}; border: none; }}
            QFrame#settingsToggleRow {{ background: {t.SETTINGS_TOGGLE_ROW_BG}; border: 1px solid {t.SETTINGS_TOGGLE_ROW_BORDER};
                border-radius: 10px; }}
            QCheckBox#settingsCheck::indicator {{ width: 40px; height: 22px; border-radius: 11px;
                background: rgba(255, 255, 255, 0.15); }}
            QCheckBox#settingsCheck::indicator:checked {{ background: {t.ACCENT_CYAN}; }}
            QSlider#settingsSlider::groove:horizontal {{ height: 4px; background: rgba(255, 255, 255, 0.14); border-radius: 2px; }}
            QSlider#settingsSlider::sub-page:horizontal {{ background: {t.ACCENT_CYAN}; border-radius: 2px; }}
            QSlider#settingsSlider::handle:horizontal {{ width: 14px; margin: -5px 0; border-radius: 7px;
                background: {t.TEXT_PRIMARY}; }}
            """
        )

    def _clear_error(self) -> None:
        self.error_label.setText("")
        self.error_label.setVisible(False)

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(True)

    def _on_test_clicked(self) -> None:
        if self._test_handler is not None:
            try:
                self._test_handler(int(self.volume_slider.value()))
            except Exception as exc:
                self._show_error(f"试听失败：{exc}")

    def _on_save_clicked(self) -> None:
        self._clear_error()
        if self.hotkey_edit.recording:
            self._show_error("请先完成热键录制（按 Esc 取消）")
            return
        try:
            hotkey = normalize_hotkey(self.hotkey_edit.hotkey)
        except HotkeyConfigError as exc:
            self._show_error(str(exc))
            return
        entered_key = self.api_key_edit.text().strip()
        if entered_key:
            api_key_value: str | None = entered_key
        elif self._effective_api_key:
            api_key_value = None
        else:
            self._show_error("请填写 DeepSeek API Key")
            return
        voice = str(self.voice_combo.currentData() or "stella")
        form = SettingsFormData(
            api_key=api_key_value,
            voice_id=voice,
            effect_volume=int(self.volume_slider.value()),
            hotkey=hotkey,
            autostart=self.autostart_checkbox.isChecked(),
        )
        if self._save_handler is not None:
            try:
                self._save_handler(form)
            except Exception as exc:
                message = str(getattr(exc, "user_message", "") or str(exc) or "保存失败，请重试")
                hint = str(getattr(exc, "hint", "") or "")
                self._show_error(f"{message} {hint}".strip())
                return
        self._saved_form = form
        self.accept()

    def eventFilter(self, watched: Any, event: QEvent) -> bool:  # noqa: N802
        if watched is self._title_bar:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self.move(event.globalPosition().toPoint() - self._drag_offset)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._drag_offset = None
                return True
        return super().eventFilter(watched, event)

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(
                area.x() + (area.width() - self.width()) // 2,
                area.y() + max(0, (area.height() - self.height()) // 2),
            )
        self.raise_()
        self.activateWindow()
