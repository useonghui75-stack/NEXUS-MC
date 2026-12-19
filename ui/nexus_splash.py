"""NEXUS MC v5.0 — Animated Startup Splash Screen."""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QFrame, QLabel, QProgressBar, QVBoxLayout, QWidget

from core.nexus_icons import render_nexus_emblem

class NexusSplash(QWidget):
    def __init__(self, on_finished):
        super().__init__()
        self.on_finished = on_finished
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(480, 300)

        card = QFrame(self)
        card.setGeometry(10, 10, 460, 280)
        card.setStyleSheet("""
            QFrame {
                background-color: #0b0d14;
                border: 2px solid #7c3aed;
                border-radius: 16px;
            }
        """)
        vl = QVBoxLayout(card)
        vl.setAlignment(Qt.AlignCenter)
        vl.setContentsMargins(28, 24, 28, 24)
        vl.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(render_nexus_emblem(84))
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("border: none;")
        vl.addWidget(logo)

        title = QLabel("NEXUS MC")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("border: none; color: #f8fafc; font-size: 18pt; font-weight: 900; letter-spacing: 3px;")
        vl.addWidget(title)

        slogan = QLabel("One Launcher. Infinite Possibilities.")
        slogan.setAlignment(Qt.AlignCenter)
        slogan.setStyleSheet("border: none; color: #22d3ee; font-size: 9.5pt; font-weight: 700; letter-spacing: 1px;")
        vl.addWidget(slogan)

        self.step_lbl = QLabel("Initializing Java & Modrinth Subsystems...")
        self.step_lbl.setAlignment(Qt.AlignCenter)
        self.step_lbl.setStyleSheet("border: none; color: #94a3b8; font-size: 8.5pt;")
        vl.addWidget(self.step_lbl)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setStyleSheet("""
            QProgressBar { background-color: #161b29; border: none; border-radius: 4px; }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:0.5 #3b82f6, stop:1 #06b6d4);
                border-radius: 4px;
            }
        """)
        vl.addWidget(self.bar)

        self.progress = 0
        self.steps = [
            (20, "Scanning /usr/lib/jvm Runtimes..."),
            (48, "Loading Instance & Server Studio Profiles..."),
            (76, "Binding Modrinth & PaperMC Fill v3 APIs..."),
            (100, "NEXUS OS Ready."),
        ]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(22)

    def _tick(self):
        self.progress += 4
        self.bar.setValue(min(100, self.progress))
        for threshold, msg in self.steps:
            if self.progress <= threshold:
                self.step_lbl.setText(msg)
                break
        if self.progress >= 100:
            self.timer.stop()
            self.close()
            self.on_finished()
