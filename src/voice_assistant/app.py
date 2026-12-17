"""应用入口：托盘 + HUD + 全局热键 + 语音管线。"""

from __future__ import annotations

import sys

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import theme
from .audio import AudioPlayer, Recorder
from .config import load_settings
from .deepseek import DeepSeekClient
from .executor import Executor
from .hotkey import GlobalHotkey
from .hud import HudWindow
from .logging_setup import get_logger, redact, setup_logging
from .models import STATE_ERROR, HudUpdate
from .pipeline import Pipeline
from .screen import ScreenCapture


class _UiBridge(QObject):
    updated = Signal(object)


def _make_tray_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    gradient = QLinearGradient(0, 0, 64, 64)
    gradient.setColorAt(0, QColor(theme.ACCENT_INDIGO))
    gradient.setColorAt(1, QColor(theme.ACCENT_CYAN))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(4, 4, 56, 56, 16, 16)
    font = QFont()
    font.setFamilies(theme.FONT_FAMILIES)
    font.setBold(True)
    font.setPixelSize(34)
    painter.setFont(font)
    painter.setPen(QColor("#0B1224"))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "语")
    painter.end()
    return QIcon(pixmap)


def main(argv: list[str] | None = None) -> int:
    settings = load_settings()
    logger = setup_logging(settings.api_key)
    logger.info("启动语音助手")
    app = QApplication(list(sys.argv if argv is None else argv))
    app.setApplicationName("语音助手")
    app.setQuitOnLastWindowClosed(False)

    hud = HudWindow()
    bridge = _UiBridge()
    bridge.updated.connect(hud.apply_update, Qt.ConnectionType.QueuedConnection)

    client = DeepSeekClient(settings.api_key, settings.base_url, settings.model, settings.voice_id)
    screen = ScreenCapture()
    executor = Executor(bounds_provider=screen.monitor_size)
    pipeline = Pipeline(
        client=client,
        recorder=Recorder(),
        player=AudioPlayer(),
        on_update=bridge.updated.emit,
        screen=screen,
        executor=executor,
    )
    hotkey = GlobalHotkey(pipeline.on_hotkey_press, pipeline.on_hotkey_release)

    hud.apply_update(pipeline.initial_update())
    hud.show()

    try:
        hotkey.start()
    except Exception as exc:
        logger.exception("全局热键启动失败")
        bridge.updated.emit(
            HudUpdate(state=STATE_ERROR, message="全局热键启动失败", hint=redact(str(exc)))
        )

    tray = QSystemTrayIcon(_make_tray_icon(), app)
    tray.setToolTip("语音助手 · Ctrl+Shift+Space 按住说话")
    menu = QMenu()
    quit_action = menu.addAction("退出语音助手")
    quit_action.triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.show()
    if not QSystemTrayIcon.isSystemTrayAvailable():
        logger.warning("系统托盘不可用")

    def cleanup() -> None:
        try:
            hotkey.stop()
        except Exception:
            logger.exception("停止热键监听异常")
        pipeline.shutdown()
        tray.hide()
        logger.info("已退出语音助手")

    app.aboutToQuit.connect(cleanup)
    return app.exec()
