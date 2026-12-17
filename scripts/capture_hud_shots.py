"""离屏渲染 HUD 各状态截图，用于界面验收。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from voice_assistant.hud import HudWindow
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

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "eo" / "changes" / "02-computer-use" / "shots"
WIDTH, HEIGHT = 1280, 800

SCENARIOS = [
    ("idle", HudUpdate(state=STATE_IDLE), "idle"),
    ("recording", HudUpdate(state=STATE_RECORDING), "recording"),
    ("recognizing", HudUpdate(state=STATE_RECOGNIZING), "recognizing"),
    ("thinking", HudUpdate(state=STATE_THINKING, transcript="明天北京天气怎么样？适合去颐和园吗？"), "thinking"),
    (
        "speaking",
        HudUpdate(
            state=STATE_SPEAKING,
            transcript="明天北京天气怎么样？适合去颐和园吗？",
            answer="明天北京晴，最高 12℃，北风 3 级，早晚偏凉。颐和园逛半天没问题，建议十点后再去，带上外套。",
        ),
        "speaking",
    ),
    (
        "error",
        HudUpdate(
            state=STATE_ERROR,
            message="未配置 DeepSeek API Key",
            hint="在项目根目录的 .env 中设置 DEEPSEEK_API_KEY 后重启助手",
        ),
        "error",
    ),
    (
        "acting",
        HudUpdate(
            state=STATE_ACTING,
            transcript="帮我打开记事本并输入今天的待办",
            detail="查看屏幕（记事本 - 无标题）",
            hint="再按热键可打断",
        ),
        "acting",
    ),
    (
        "confirm",
        HudUpdate(
            state=STATE_ACTING,
            transcript="帮我发送消息",
            detail="需要确认：点击发送按钮",
            hint="按住热键说「确认」继续，说其他内容取消",
        ),
        "confirm",
    ),
]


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
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 14))
    painter.drawRoundedRect(QRectF(72, 64, 760, 520), 14, 14)
    painter.end()
    return image


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--prefix", default="2")
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    hud = HudWindow()
    hud.show()
    background = make_background()
    for name, update, _ in SCENARIOS:
        hud.apply_update(update)
        QTest.qWait(120)
        pixmap = hud.grab()
        pixmap.setDevicePixelRatio(1.0)
        canvas = background.copy()
        painter = QPainter(canvas)
        x = (WIDTH - pixmap.width()) // 2
        y = HEIGHT - pixmap.height() - 56
        painter.drawPixmap(x, y, pixmap)
        painter.end()
        target = out_dir / f"{args.prefix}-{name}.png"
        canvas.save(str(target))
        try:
            shown = target.relative_to(ROOT)
        except ValueError:
            shown = target
        print(f"saved {shown} ({pixmap.width()}x{pixmap.height()})")
    hud.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
