"""应用入口：托盘 + HUD + 可配置全局热键 + 设置窗 + 单实例。"""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import theme
from .audio import AudioPlayer, Recorder, sound_path
from .autostart import AutostartManager
from .config import UserConfig, load_settings, load_user_config, save_user_config
from .deepseek import DeepSeekClient
from .executor import Executor
from .hotkey import GlobalHotkey
from .hud import HudWindow
from .logging_setup import get_logger, redact, resolve_log_dir, setup_logging
from .models import STATE_ERROR, HudUpdate
from .pipeline import Pipeline
from .screen import ScreenCapture
from .settings_ui import SettingsDialog, SettingsFormData
from .single_instance import SingleInstance


class _UiBridge(QObject):
    updated = Signal(object)


def open_log_folder() -> bool:
    try:
        folder = resolve_log_dir()
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(str(folder))  # type: ignore[attr-defined]
        return True
    except Exception as exc:
        get_logger("app").warning("打开日志文件夹失败：%s", exc)
        return False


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
    instance = SingleInstance()
    if not instance.acquire():
        logger.info("语音助手已在运行，本次启动退出")
        return 0
    logger.info("启动语音助手")
    app = QApplication(list(sys.argv if argv is None else argv))
    app.setApplicationName("语音助手")
    app.setQuitOnLastWindowClosed(False)

    hud = HudWindow()
    bridge = _UiBridge()
    bridge.updated.connect(hud.apply_update, Qt.ConnectionType.QueuedConnection)

    client = DeepSeekClient(settings.api_key, settings.base_url, settings.model, settings.voice_id)
    player = AudioPlayer(effect_volume=settings.effect_volume)
    screen = ScreenCapture()
    executor = Executor(bounds_provider=screen.monitor_size)
    pipeline = Pipeline(
        client=client,
        recorder=Recorder(),
        player=player,
        on_update=bridge.updated.emit,
        screen=screen,
        executor=executor,
    )
    hotkey = GlobalHotkey(
        pipeline.on_hotkey_press,
        pipeline.on_hotkey_release,
        hotkey=settings.hotkey,
    )
    autostart = AutostartManager()
    runtime = {
        "hotkey": settings.hotkey,
        "voice_id": settings.voice_id,
        "effect_volume": settings.effect_volume,
        "api_key_source": settings.api_key_source,
    }

    hud.apply_update(pipeline.initial_update())
    hud.show()

    try:
        hotkey.start()
    except Exception as exc:
        logger.exception("全局热键启动失败")
        bridge.updated.emit(
            HudUpdate(state=STATE_ERROR, message="全局热键启动失败", hint=redact(str(exc)))
        )

    def test_volume(percent: int) -> None:
        AudioPlayer(effect_volume=percent).play_effect(sound_path("voice-start.wav"))

    def save_settings(form: SettingsFormData) -> None:
        autostart.set_enabled(form.autostart)
        existing = load_user_config()
        stored_key = form.api_key if form.api_key is not None else existing.api_key
        save_user_config(
            UserConfig(
                api_key=stored_key,
                voice_id=form.voice_id,
                effect_volume=form.effect_volume,
                hotkey=form.hotkey,
            )
        )
        if form.api_key is not None:
            client.set_api_key(form.api_key)
            runtime["api_key_source"] = "config"
        client.set_voice_id(form.voice_id)
        player.set_effect_volume(form.effect_volume)
        runtime["voice_id"] = form.voice_id
        runtime["effect_volume"] = form.effect_volume
        runtime["hotkey"] = form.hotkey
        logger.info("设置已保存：音色=%s 音量=%s 热键=%s", form.voice_id, form.effect_volume, form.hotkey)

    def open_settings() -> None:
        hotkey.stop()
        was_missing_key = not client.has_api_key
        try:
            dialog = SettingsDialog(
                effective_api_key=client.has_api_key,
                api_key_source=runtime["api_key_source"],
                voice_id=runtime["voice_id"],
                effect_volume=runtime["effect_volume"],
                hotkey=runtime["hotkey"],
                autostart_enabled=autostart.is_enabled(),
                on_test_volume=test_volume,
                on_save=save_settings,
            )
            dialog.exec()
            if was_missing_key and client.has_api_key:
                hud.apply_update(pipeline.initial_update())
        finally:
            try:
                hotkey.set_hotkey(runtime["hotkey"])
            except Exception as exc:
                logger.exception("重启热键监听失败")
                bridge.updated.emit(
                    HudUpdate(state=STATE_ERROR, message="热键监听启动失败", hint=redact(str(exc)))
                )

    tray = QSystemTrayIcon(_make_tray_icon(), app)
    tray.setToolTip("语音助手 · 按住热键说话")
    menu = QMenu()
    settings_action = menu.addAction("设置…")
    settings_action.triggered.connect(lambda *_: open_settings())
    log_action = menu.addAction("打开日志文件夹")
    log_action.triggered.connect(lambda *_: open_log_folder())
    menu.addSeparator()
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
        instance.release()
        logger.info("已退出语音助手")

    app.aboutToQuit.connect(cleanup)
    return app.exec()
