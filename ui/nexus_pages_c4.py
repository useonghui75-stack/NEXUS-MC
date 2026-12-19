"""NEXUS MC PRO — Chunk 4: Accounts & Skin Studio + 54-Theme Studio, Automation Scripts & Feature Registry."""
import shutil
import subprocess
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.auth import offline_uuid
from core.nexus_design import get_nexus_pro_qss
from core.nexus_icons import make_vector_icon

ACCENT_PAIRS = {
    "Nexus Emerald & Gold": ("#10b981", "#f59e0b"),
    "Cyber Cyan & Magenta": ("#06b6d4", "#ec4899"),
    "Lunar Arctic & Silver": ("#38bdf8", "#e2e8f0"),
    "Crimson Pulse & Gold": ("#ef4444", "#f59e0b"),
    "Ultraviolet & Cyan": ("#a855f7", "#22d3ee"),
    "Matrix Lime & Emerald": ("#22c55e", "#84cc16"),
    "Solar Orange & Amber": ("#f97316", "#eab308"),
    "Cobalt Blue & Ice": ("#3b82f6", "#7dd3fc"),
    "Rose Quartz & Violet": ("#f43f5e", "#c084fc"),
}

SURFACE_MODES = {
    "Obsidian Slate": ("#0d1017", "#11151f", "#151a26"),
    "Deep Midnight": ("#070a12", "#0c111d", "#12192b"),
    "Carbon Void": ("#08080a", "#101014", "#17171d"),
    "Abyssal Teal": ("#061012", "#0b191c", "#112428"),
    "Royal Indigo": ("#0b0914", "#120f21", "#19152e"),
    "Graphite Pro": ("#101216", "#16191f", "#1e222a"),
}

AUTOMATION_SCRIPTS = {
    "[Performance] Enable OpenGL GPU Threaded GL": "export MESA_GLTHREAD=true && glxinfo -B 2>/dev/null | head -n 8 || echo 'MESA_GLTHREAD=true ready'",
    "[Performance] Audit CPU & Free RAM on Linux": "lscpu | grep -E 'Model name|CPU\\(s\\)' && free -h",
    "[Minecraft] Purge Old Compressed Crash/Game Logs": "find ~/.local/share/custom-mc-launcher/instances -name '*.log.gz' -delete && echo 'Old logs cleaned.'",
    "[Minecraft] Backup All Instances & Worlds": "mkdir -p ~/nexus-backups && tar -czf ~/nexus-backups/instances-$(date +%F_%H%M).tar.gz -C ~/.local/share/custom-mc-launcher instances && echo 'Backup saved to ~/nexus-backups/'",
    "[Runtimes] List All Installed Java Versions": "ls -la /usr/lib/jvm 2>/dev/null || which java",
}

FEATURE_REGISTRY = [
    ("Offline / Cracked Auth (UUIDv3)", "Completed", "Generates deterministic Minecraft offline UUIDs for any username"),
    ("Vanilla & Fabric Auto-Installer", "Completed", "16-thread SHA-1 verified downloader + Fabric Meta resolver"),
    ("Multi-Java Runtime Router", "Completed", "Auto-detects Java 8, 17, 21, 25 in /usr/lib/jvm"),
    ("Modrinth Mods, Shaders & Packs", "Completed", "Live search & 1-click install into active instance folders"),
    ("NEXUS Server Studio (Host)", "Completed", "Creates & runs Paper, Purpur, Fabric & Vanilla servers locally"),
    ("54-Theme Studio & Vector Icons", "Completed", "6 dark surfaces x 9 neon/pro accents + custom QPainter icons"),
    ("Bedrock Edition Linux Bridge", "Requires External App", "Launches mcpelauncher-client if installed via Flatpak"),
    ("Forge / NeoForge Auto-Patcher", "Planned", "Requires Forge installer processor execution pipeline"),
    ("Microsoft OAuth Login", "Planned", "Requires registered Azure App Client ID"),
]


class AccountsSkinsPage(QWidget):
    account_selected = pyqtSignal(str)

    def __init__(self, get_account_combo_fn, get_active_profile_fn):
        super().__init__()
        self.get_account_combo = get_account_combo_fn
        self.get_active_profile = get_active_profile_fn
        self._build_ui()

    def _build_ui(self):
        hl = QHBoxLayout(self)
        hl.setContentsMargins(18, 16, 18, 16)
        hl.setSpacing(14)

        left = QFrame()
        left.setObjectName("GlassCard")
        ll = QVBoxLayout(left)
        hdr = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(make_vector_icon("user", "#10b981", 20).pixmap(20, 20))
        hdr.addWidget(ic)
        hdr.addWidget(QLabel("<b>ACCOUNTS & OFFLINE UUID</b>"))
        hdr.addStretch()
        ll.addLayout(hdr)

        self.acc_list = QListWidget()
        self.acc_list.currentTextChanged.connect(self._on_pick_acc)
        ll.addWidget(self.acc_list)

        add_row = QHBoxLayout()
        self.new_user_edit = QLineEdit()
        self.new_user_edit.setPlaceholderText("New offline username...")
        b_add = QPushButton(" Add Account")
        b_add.setIcon(make_vector_icon("user", "#090d16", 15))
        b_add.setObjectName("CardLaunchBtn")
        b_add.clicked.connect(self._add_acc)
        add_row.addWidget(self.new_user_edit)
        add_row.addWidget(b_add)
        ll.addLayout(add_row)

        self.uuid_lbl = QLabel("UUIDv3: -")
        self.uuid_lbl.setStyleSheet("color: #38bdf8; font-family: Monospace; font-size: 8.5pt;")
        ll.addWidget(self.uuid_lbl)
        hl.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("GlassCard")
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("<b>CUSTOM SKIN & CAPE STUDIO</b>"))
        self.skin_preview = QLabel("No custom 64x64 skin PNG imported yet.")
        self.skin_preview.setAlignment(Qt.AlignCenter)
        self.skin_preview.setMinimumHeight(240)
        rl.addWidget(self.skin_preview)

        b_import = QPushButton(" Import Skin PNG")
        b_import.setIcon(make_vector_icon("folder", "#090d16", 16))
        b_import.setObjectName("CardLaunchBtn")
        b_import.clicked.connect(self._import_skin)
        rl.addWidget(b_import)
        rl.addStretch()
        hl.addWidget(right, 1)

    def sync_accounts(self):
        combo = self.get_account_combo()
        self.acc_list.blockSignals(True)
        self.acc_list.clear()
        for i in range(combo.count()):
            self.acc_list.addItem(combo.itemText(i))
        self.acc_list.setCurrentRow(combo.currentIndex())
        self.acc_list.blockSignals(False)
        self.uuid_lbl.setText(f"UUIDv3: {offline_uuid(combo.currentText() or 'Player')}")

    def _on_pick_acc(self, name: str):
        if name:
            self.get_account_combo().setCurrentText(name)
            self.uuid_lbl.setText(f"UUIDv3: {offline_uuid(name)}")

    def _add_acc(self):
        name = self.new_user_edit.text().strip()
        if name:
            combo = self.get_account_combo()
            combo.addItem(name)
            combo.setCurrentText(name)
            self.new_user_edit.clear()
            self.sync_accounts()

    def _import_skin(self):
        p = self.get_active_profile()
        if not p:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select Minecraft Skin PNG", str(Path.home()), "PNG Images (*.png)")
        if path:
            dest = p.game_dir / "custom_skin.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
            self.skin_preview.setPixmap(QPixmap(str(dest)).scaled(210, 210, Qt.KeepAspectRatio, Qt.FastTransformation))


class SettingsStudioPage(QWidget):
    theme_applied = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(18, 16, 18, 16)

        tabs = QTabWidget()

        # Tab 1: 54-Theme Studio & Wallpaper
        t_theme = QWidget()
        fl = QFormLayout(t_theme)

        self.surface_combo = QComboBox()
        self.surface_combo.addItems(list(SURFACE_MODES.keys()))
        self.surface_combo.currentTextChanged.connect(self._apply_custom_theme)
        fl.addRow("Base Surface (6 Architectures):", self.surface_combo)

        self.accent_combo = QComboBox()
        self.accent_combo.addItems(list(ACCENT_PAIRS.keys()))
        self.accent_combo.currentTextChanged.connect(self._apply_custom_theme)
        fl.addRow("Accent Palette (9 Neon/Pro Modes):", self.accent_combo)

        self.theme_count_lbl = QLabel("Active Combination: 1 of 54 Built-In Themes")
        self.theme_count_lbl.setStyleSheet("color: #34d399; font-weight: bold;")
        fl.addRow("Theme Matrix:", self.theme_count_lbl)

        b_desk = QPushButton(" Create Desktop Games Menu Shortcut")
        b_desk.setIcon(make_vector_icon("settings", "#090d16", 16))
        b_desk.setObjectName("CardLaunchBtn")
        b_desk.clicked.connect(self._make_shortcut)
        fl.addRow("Desktop Integration:", b_desk)
        tabs.addTab(t_theme, "54-Theme Studio")

        # Tab 2: Automation Scripts & Terminal
        t_scripts = QWidget()
        sl = QVBoxLayout(t_scripts)
        top_s = QHBoxLayout()
        self.script_combo = QComboBox()
        self.script_combo.addItems(list(AUTOMATION_SCRIPTS.keys()))
        self.script_combo.currentTextChanged.connect(lambda k: self.script_box.setPlainText(AUTOMATION_SCRIPTS[k]))
        b_run = QPushButton(" Run Script")
        b_run.setIcon(make_vector_icon("play", "#090d16", 15))
        b_run.setObjectName("CardLaunchBtn")
        b_run.clicked.connect(self._run_script)
        top_s.addWidget(self.script_combo, 1)
        top_s.addWidget(b_run)
        sl.addLayout(top_s)

        self.script_box = QTextEdit()
        self.script_box.setFont(QFont("Monospace", 9))
        self.script_box.setMaximumHeight(90)
        self.script_box.setPlainText(next(iter(AUTOMATION_SCRIPTS.values())))
        sl.addWidget(self.script_box)

        self.script_out = QTextEdit()
        self.script_out.setReadOnly(True)
        self.script_out.setFont(QFont("Monospace", 9))
        sl.addWidget(self.script_out, 1)
        tabs.addTab(t_scripts, "Automation Scripts")

        # Tab 3: Honest Feature Registry
        t_reg = QWidget()
        rl = QVBoxLayout(t_reg)
        reg_table = QTableWidget(len(FEATURE_REGISTRY), 3)
        reg_table.setHorizontalHeaderLabels(["Module / Feature", "Status", "Technical Details"])
        reg_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        for r, (feat, status, desc) in enumerate(FEATURE_REGISTRY):
            reg_table.setItem(r, 0, QTableWidgetItem(feat))
            reg_table.setItem(r, 1, QTableWidgetItem(status))
            reg_table.setItem(r, 2, QTableWidgetItem(desc))
        rl.addWidget(reg_table)
        tabs.addTab(t_reg, "Feature Registry")

        vl.addWidget(tabs)

    def _apply_custom_theme(self):
        bg, panel, card = SURFACE_MODES[self.surface_combo.currentText()]
        acc, gold = ACCENT_PAIRS[self.accent_combo.currentText()]
        qss = get_nexus_pro_qss(acc, gold)
        qss = qss.replace("#0d1017", bg).replace("#11151f", panel).replace("#151a26", card)
        idx = self.surface_combo.currentIndex() * 9 + self.accent_combo.currentIndex() + 1
        self.theme_count_lbl.setText(f"Active Combination: #{idx} of 54 Built-In Themes")
        self.theme_applied.emit(qss)

    def _run_script(self):
        cmd = self.script_box.toPlainText().strip()
        if cmd:
            res = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=20)
            self.script_out.setPlainText((res.stdout + "\n" + res.stderr).strip())

    def _make_shortcut(self):
        desk = Path.home() / ".local/share/applications/nexus-mc-pro.desktop"
        desk.parent.mkdir(parents=True, exist_ok=True)
        desk.write_text(f"[Desktop Entry]\nType=Application\nName=NEXUS MC PRO\nExec=python3 {Path.home()}/mc-launcher/main.py\nIcon=applications-games\nTerminal=false\nCategories=Game;\n", encoding="utf-8")
        QMessageBox.information(self, "Shortcut Created", "NEXUS MC PRO added to your Desktop Games menu!")
