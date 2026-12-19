"""NEXUS MC v6.0 — Noctra-Inspired Geometric 'N' Monogram & Minimalist Vector Icons."""
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

def render_nexus_emblem(size: int = 44) -> QPixmap:
    """Renders the crisp bold geometric 'N' monogram logo."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)

    # Bold geometric 'N' polygon
    n_path = QPainterPath()
    n_path.moveTo(s * 0.20, s * 0.82)
    n_path.lineTo(s * 0.20, s * 0.18)
    n_path.lineTo(s * 0.38, s * 0.18)
    n_path.lineTo(s * 0.62, s * 0.56)
    n_path.lineTo(s * 0.62, s * 0.18)
    n_path.lineTo(s * 0.80, s * 0.18)
    n_path.lineTo(s * 0.80, s * 0.82)
    n_path.lineTo(s * 0.62, s * 0.82)
    n_path.lineTo(s * 0.38, s * 0.44)
    n_path.lineTo(s * 0.38, s * 0.82)
    n_path.closeSubpath()

    grad = QLinearGradient(0, 0, s, s)
    grad.setColorAt(0.0, QColor("#ffffff"))
    grad.setColorAt(1.0, QColor("#94a3b8"))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.NoPen)
    p.drawPath(n_path)
    p.end()
    return pix

def make_vector_icon(kind: str, color: str = "#cbd5e1", size: int = 20) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    s = float(size)

    if kind == "home":
        roof = QPainterPath()
        roof.moveTo(s * 0.16, s * 0.48)
        roof.lineTo(s * 0.50, s * 0.18)
        roof.lineTo(s * 0.84, s * 0.48)
        p.drawPath(roof)
        p.drawRect(QRectF(s * 0.26, s * 0.46, s * 0.48, s * 0.36))
    elif kind == "cube":
        p.drawRect(QRectF(s * 0.22, s * 0.26, s * 0.56, s * 0.56))
        p.drawLine(QPointF(s * 0.22, s * 0.44), QPointF(s * 0.78, s * 0.44))
        p.drawLine(QPointF(s * 0.50, s * 0.44), QPointF(s * 0.50, s * 0.82))
    elif kind == "mods":
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.20, s * 0.26, s * 0.26), 3, 3)
        p.drawRoundedRect(QRectF(s * 0.54, s * 0.20, s * 0.26, s * 0.26), 3, 3)
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.54, s * 0.26, s * 0.26), 3, 3)
        p.drawRoundedRect(QRectF(s * 0.54, s * 0.54, s * 0.26, s * 0.26), 3, 3)
    elif kind == "shaders":
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.18, s * 0.18)
        for dx, dy in [(0,-1),(0,1),(-1,0),(1,0),(-0.7,-0.7),(0.7,-0.7),(-0.7,0.7),(0.7,0.7)]:
            p.drawLine(QPointF(s*(0.5+dx*0.26), s*(0.5+dy*0.26)), QPointF(s*(0.5+dx*0.36), s*(0.5+dy*0.36)))
    elif kind == "globe":
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.32, s * 0.32)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.15, s * 0.32)
        p.drawLine(QPointF(s * 0.18, s * 0.50), QPointF(s * 0.82, s * 0.50))
    elif kind == "bolt":
        bolt = QPainterPath()
        bolt.moveTo(s * 0.56, s * 0.14)
        bolt.lineTo(s * 0.26, s * 0.54)
        bolt.lineTo(s * 0.50, s * 0.54)
        bolt.lineTo(s * 0.44, s * 0.86)
        bolt.lineTo(s * 0.74, s * 0.46)
        bolt.lineTo(s * 0.50, s * 0.46)
        bolt.closeSubpath()
        p.drawPath(bolt)
    elif kind == "server":
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.20, s * 0.64, s * 0.24), 3, 3)
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.54, s * 0.64, s * 0.24), 3, 3)
        p.drawPoint(QPointF(s * 0.28, s * 0.32))
        p.drawPoint(QPointF(s * 0.28, s * 0.66))
    elif kind == "user":
        p.drawEllipse(QPointF(s * 0.50, s * 0.34), s * 0.16, s * 0.16)
        arc = QPainterPath()
        arc.moveTo(s * 0.22, s * 0.82)
        arc.quadTo(s * 0.50, s * 0.56, s * 0.78, s * 0.82)
        p.drawPath(arc)
    elif kind == "settings":
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.16, s * 0.16)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.32, s * 0.32)
    elif kind == "play":
        tri = QPainterPath()
        tri.moveTo(s * 0.28, s * 0.20)
        tri.lineTo(s * 0.80, s * 0.50)
        tri.lineTo(s * 0.28, s * 0.80)
        tri.closeSubpath()
        p.setBrush(QBrush(QColor(color)))
        p.drawPath(tri)
    elif kind == "download":
        p.drawLine(QPointF(s * 0.50, s * 0.18), QPointF(s * 0.50, s * 0.66))
        p.drawLine(QPointF(s * 0.32, s * 0.48), QPointF(s * 0.50, s * 0.66))
        p.drawLine(QPointF(s * 0.68, s * 0.48), QPointF(s * 0.50, s * 0.66))
        p.drawLine(QPointF(s * 0.22, s * 0.80), QPointF(s * 0.78, s * 0.80))
    elif kind == "folder":
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.30, s * 0.64, s * 0.50), 3, 3)
        p.drawLine(QPointF(s * 0.18, s * 0.30), QPointF(s * 0.44, s * 0.30))

    p.end()
    return QIcon(pix)
