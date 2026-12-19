from collections import deque
from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QWidget

def apply_card_glow(widget: QWidget, color_hex: str = "#8b5cf6", blur: int = 22) -> None:
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, 3)
    c = QColor(color_hex)
    c.setAlpha(75)
    eff.setColor(c)
    widget.setGraphicsEffect(eff)

def fade_in_widget(widget: QWidget, duration_ms: int = 180) -> None:
    prev = getattr(widget, "_active_fade", None)
    if prev is not None:
        try:
            prev.stop()
        except RuntimeError:
            pass
    eff = widget.graphicsEffect()
    if not isinstance(eff, QGraphicsOpacityEffect):
        eff = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(duration_ms)
    anim.setStartValue(0.35)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start(QPropertyAnimation.KeepWhenStopped)
    widget._active_fade = anim

class TelemetrySparkline(QWidget):
    def __init__(self, line_color: str = "#8b5cf6", max_points: int = 36):
        super().__init__()
        self.samples = deque([0.0] * max_points, maxlen=max_points)
        self.line_color = QColor(line_color)
        self.setMinimumHeight(44)
        self.setMaximumHeight(48)

    def push(self, value_pct: float) -> None:
        self.samples.append(max(0.0, min(100.0, float(value_pct))))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        p.setPen(QPen(QColor("#1e293b"), 1))
        p.drawLine(0, int(h * 0.5), int(w), int(h * 0.5))
        if len(self.samples) < 2:
            p.end()
            return
        step = w / (len(self.samples) - 1)
        path = QPainterPath()
        fill_path = QPainterPath()
        fill_path.moveTo(0, h)
        for i, val in enumerate(self.samples):
            x = i * step
            y = h - (val / 100.0) * (h - 6.0) - 3.0
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
            fill_path.lineTo(x, y)
        fill_path.lineTo(w, h)
        fill_path.closeSubpath()
        grad = QLinearGradient(0, 0, 0, h)
        top_c = QColor(self.line_color)
        top_c.setAlpha(70)
        bot_c = QColor(self.line_color)
        bot_c.setAlpha(5)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)
        p.fillPath(fill_path, QBrush(grad))
        p.setPen(QPen(self.line_color, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.end()
