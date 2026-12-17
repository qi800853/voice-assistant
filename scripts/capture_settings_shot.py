"""离屏/窗口渲染设置窗截图，用于界面验收。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from voice_assistant.settings_ui import SettingsDialog

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "eo" / "changes" / "03-settings-startup" / "shots"
WIDTH, HEIGHT = 1280, 900


def make_background() -> QImage:
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    gradient = QLinearGradient(0, 0, WIDTH, HEIGHT)
    gradient.setColorAt(0.0, QColor("#0B1224"))
    gradient.setColorAt(0.48, QColor("#131D3A"))
    gradient.setColorAt(1.0, QColor("#1B1F46"))
    painter.fillRect(0, 0, WIDTH, HEIGHT, gradient)
    for cx, cy, radius, color in [
        (0.12, 0.18, 520, QColor(56, 189, 248, 64)),
        (0.88, 0.78, 480, QColor(129, 140, 248, 76)),
        (0.70, 0.12, 420, QColor(45, 212, 191, 46)),
    ]:
        radial = QRadialGradient(QPointF(cx * WIDTH, cy * HEIGHT), radius)
        radial.setColorAt(0, color)
        radial.setColorAt(1, QColor(0, 0, 0, 0))
        painter.fillRect(0, 0, WIDTH, HEIGHT, radial)
    painter.end()
    return image


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(
        effective_api_key="sk-saved",
        api_key_source="config",
        voice_id="stella",
        effect_volume=60,
        hotkey="ctrl+shift+space",
        autostart_enabled=True,
    )
    dialog.show()
    QTest.qWait(180)
    pixmap = dialog.grab()
    pixmap.setDevicePixelRatio(1.0)
    canvas = make_background()
    painter = QPainter(canvas)
    x = (WIDTH - pixmap.width()) // 2
    y = (HEIGHT - pixmap.height()) // 2
    painter.drawPixmap(x, y, pixmap)
    painter.end()
    target = out_dir / "3-settings.png"
    canvas.save(str(target))
    try:
        shown = target.relative_to(ROOT)
    except ValueError:
        shown = target
    print(f"saved {shown} ({pixmap.width()}x{pixmap.height()})")
    dialog.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
