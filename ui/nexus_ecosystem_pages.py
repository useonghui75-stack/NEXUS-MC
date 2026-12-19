"""NEXUS MC v5.0 — Performance Lab & Backups / Crash Report Center."""
import subprocess
import tarfile
from datetime import datetime
from pathlib import Path

import psutil
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import BASE_DIR, save_profile
from core.nexus_icons import make_vector_icon
from ui.nexus_effects import TelemetrySparkline

PERF_PROFILES = {
    "Potato / Minimal Heap": ("-XX:+UseSerialGC -Xmn128M", "Single-threaded low-overhead GC for minimal RAM usage."),
    "Low-End Balanced": ("-XX:+UseG1GC -XX:MaxGCPauseMillis=200", "Standard G1 collector balancing throughput and stutter."),
    "Competitive Low-Latency": ("-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=50 -XX:+UnlockExperimentalVMOptions -XX:+AlwaysPreTouch", "Pre-touches heap pages and caps GC pauses at 50ms for PvP."),
    "Ultra Java 21/25 ZGC": ("-XX:+UseZGC -XX:+ZGenerational -XX:+AlwaysPreTouch", "Sub-millisecond generational ZGC pauses on modern JDK 21/25."),
}

class PerformanceLabPage(QWidget):
    def __init__(self, get_active_profile_fn, on_profile_updated):
        super().__init__()
        self.get_active_profile = get_active_profile_fn
        self.on_profile_updated = on_profile_updated
        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1500)

    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(18, 16, 18, 16)
        vl.setSpacing(12)

        grid = QGridLayout()
        cpu_card = QFrame()
        cpu_card.setObjectName("GlassCard")
        cl = QVBoxLayout(cpu_card)
        self.cpu_lbl = QLabel("<b>CPU TELEMETRY (Multi-Core CPU)</b>")
        self.cpu_graph = TelemetrySparkline("#8b5cf6")
        cl.addWidget(self.cpu_lbl)
        cl.addWidget(self.cpu_graph)
        grid.addWidget(cpu_card, 0, 0)

        ram_card = QFrame()
        ram_card.setObjectName("GlassCard")
        rl = QVBoxLayout(ram_card)
        self.ram_lbl = QLabel("<b>SYSTEM RAM TELEMETRY (System Memory)</b>")
        self.ram_graph = TelemetrySparkline("#06b6d4")
        rl.addWidget(self.ram_lbl)
        rl.addWidget(self.ram_graph)
        grid.addWidget(ram_card, 0, 1)
        vl.addLayout(grid)

        prof_card = QFrame()
        prof_card.setObjectName("GlassCard")
        pl = QVBoxLayout(prof_card)
        pl.addWidget(QLabel("<b>JVM PERFORMANCE TUNING PROFILES</b>"))
        self.prof_combo = QComboBox()
        self.prof_combo.addItems(list(PERF_PROFILES.keys()))
        self.prof_combo.currentTextChanged.connect(self._on_combo)
        pl.addWidget(self.prof_combo)

        self.desc_lbl = QLabel(PERF_PROFILES["Potato / Minimal Heap"][1])
        self.desc_lbl.setStyleSheet("color: #94a3b8;")
        pl.addWidget(self.desc_lbl)

        b_apply = QPushButton(" Apply JVM Profile to Active Instance")
        b_apply.setIcon(make_vector_icon("bolt", "#ffffff", 16))
        b_apply.setObjectName("CardLaunchBtn")
        b_apply.clicked.connect(self._apply_prof)
        pl.addWidget(b_apply)
        vl.addWidget(prof_card)
        vl.addStretch()

    def _tick(self):
        c = psutil.cpu_percent()
        m = psutil.virtual_memory().percent
        self.cpu_lbl.setText(f"<b>CPU LOAD: {c:.1f}% (16 Threads)</b>")
        self.ram_lbl.setText(f"<b>RAM USAGE: {m:.1f}%</b>")
        self.cpu_graph.push(c)
        self.ram_graph.push(m)

    def _on_combo(self, key: str):
        self.desc_lbl.setText(PERF_PROFILES[key][1])

    def _apply_prof(self):
        p = self.get_active_profile()
        if p:
            p.jvm_args = PERF_PROFILES[self.prof_combo.currentText()][0]
            save_profile(p)
            self.on_profile_updated()
            QMessageBox.information(self, "Applied", f"Updated JVM arguments for '{p.name}'.")

class BackupsCrashPage(QWidget):
    def __init__(self, get_active_profile_fn):
        super().__init__()
        self.get_active_profile = get_active_profile_fn
        self._build_ui()

    def _build_ui(self):
        hl = QHBoxLayout(self)
        hl.setContentsMargins(18, 16, 18, 16)
        hl.setSpacing(14)

        left = QFrame()
        left.setObjectName("GlassCard")
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>INSTANCE & WORLD BACKUPS</b>"))
        self.bkp_list = QListWidget()
        ll.addWidget(self.bkp_list)

        row = QHBoxLayout()
        b_make = QPushButton(" Backup Active Instance")
        b_make.setIcon(make_vector_icon("download", "#ffffff", 15))
        b_make.setObjectName("CardLaunchBtn")
        b_make.clicked.connect(self._create_backup)
        b_open = QPushButton(" Open Backup Folder")
        b_open.setIcon(make_vector_icon("folder", "#cbd5e1", 15))
        b_open.clicked.connect(self._open_bkp_dir)
        row.addWidget(b_make)
        row.addWidget(b_open)
        ll.addLayout(row)
        hl.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("GlassCard")
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("<b>LATEST CRASH REPORT & LOG INSPECTOR</b>"))
        self.crash_view = QTextEdit()
        self.crash_view.setReadOnly(True)
        self.crash_view.setFont(QFont("Monospace", 9))
        rl.addWidget(self.crash_view)
        b_scan = QPushButton(" Scan Latest Logs / Crash Reports")
        b_scan.clicked.connect(self.refresh_all)
        rl.addWidget(b_scan)
        hl.addWidget(right, 2)

    def refresh_all(self):
        bdir = BASE_DIR / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        self.bkp_list.clear()
        for f in sorted(bdir.glob("*.tar.gz"), reverse=True):
            mb = round(f.stat().st_size / (1024 * 1024), 1)
            self.bkp_list.addItem(f"{f.name} ({mb} MB)")

        p = self.get_active_profile()
        if not p:
            return
        crashes = sorted((p.game_dir / "crash-reports").glob("*.txt"), reverse=True) if (p.game_dir / "crash-reports").exists() else []
        latest_log = p.game_dir / "logs" / "latest.log"
        if crashes:
            self.crash_view.setPlainText(crashes[0].read_text(encoding="utf-8", errors="replace")[:12000])
        elif latest_log.exists():
            self.crash_view.setPlainText(latest_log.read_text(encoding="utf-8", errors="replace")[-10000:])
        else:
            self.crash_view.setPlainText("No crash reports or game logs recorded for this instance yet.")

    def _create_backup(self):
        p = self.get_active_profile()
        if not p or not p.game_dir.exists():
            return
        bdir = BASE_DIR / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        out = bdir / f"{p.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.tar.gz"
        with tarfile.open(out, "w:gz") as tar:
            tar.add(p.game_dir, arcname=p.id)
        self.refresh_all()
        QMessageBox.information(self, "Backup Saved", f"Created backup:\n{out}")

    def _open_bkp_dir(self):
        bdir = BASE_DIR / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(bdir)])
