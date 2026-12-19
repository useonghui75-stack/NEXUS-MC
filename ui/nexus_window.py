"""NEXUS MC v6.0 — Noctra-Inspired Minimalist Dark Gaming Launcher & Server Studio."""
import os
import subprocess
from pathlib import Path

import psutil
from PyQt5.QtCore import QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QKeySequence
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QShortcut,
    QSlider,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import InstanceProfile, load_profiles, save_profile
from core.modrinth import install_project_latest
from core.nexus_design import get_nexus_pro_qss
from core.nexus_icons import make_vector_icon, render_nexus_emblem
from core.runner import launch_instance
from core.server_tools import ping_mc_server
from ui.command_palette import CommandPaletteDialog
from ui.nexus_ecosystem_pages import BackupsCrashPage, PerformanceLabPage
from ui.nexus_effects import fade_in_widget
from ui.nexus_pages_c3 import ContentBrowserPage, InstancesPage
from ui.nexus_pages_c4 import AccountsSkinsPage, SettingsStudioPage

try:
    from ui.server_studio_tab import ServerStudioWidget
except Exception:
    ServerStudioWidget = None

class LaunchWorker(QThread):
    log_line = pyqtSignal(str)
    finished_code = pyqtSignal(int)

    def __init__(self, profile: InstanceProfile, username: str):
        super().__init__()
        self.profile = profile
        self.username = username

    def run(self):
        try:
            os.environ["MESA_GLTHREAD"] = "true"
            proc = launch_instance(self.profile, self.username, self.log_line.emit)
            assert proc.stdout is not None
            for line in proc.stdout:
                self.log_line.emit(line.rstrip())
            self.finished_code.emit(proc.wait())
        except Exception as exc:
            self.log_line.emit(f"[ERROR] {exc}")
            self.finished_code.emit(-1)

class NexusWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NEXUS MC")
        self.resize(1340, 800)

        self.profiles: list[InstanceProfile] = []
        self.active_idx = 0
        self.worker: LaunchWorker | None = None

        self.setStyleSheet(get_nexus_pro_qss())
        self._build_ui()
        self.reload_profiles()

        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._poll_status)
        self.status_timer.start(3500)
        self._poll_status()

        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._open_command_palette)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ================= TOP NOCTRA-STYLE NAVIGATION BAR =================
        top_nav = QFrame()
        top_nav.setObjectName("TopNav")
        top_nav.setFixedHeight(54)
        nl = QHBoxLayout(top_nav)
        nl.setContentsMargins(20, 0, 20, 0)
        nl.setSpacing(6)

        logo = QLabel()
        logo.setPixmap(render_nexus_emblem(32))
        nl.addWidget(logo)
        nl.addSpacing(18)

        self.top_btns: list[QPushButton] = []
        tabs_meta = [
            ("HOME", 0),
            ("INSTANCES", 1),
            ("MODS", 2),
            ("SHADERS", 3),
            ("MULTIPLAYER", 4),
            ("SERVER STUDIO", 5),
            ("PERFORMANCE", 6),
            ("BACKUPS", 7),
            ("ACCOUNTS", 8),
            ("SETTINGS", 9),
        ]
        for label, idx in tabs_meta:
            b = QPushButton(label)
            b.setObjectName("TopTabBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda checked, i=idx: self.switch_page(i))
            nl.addWidget(b)
            self.top_btns.append(b)

        nl.addStretch()

        b_cmd = QPushButton("Ctrl+K")
        b_cmd.setStyleSheet("font-size: 8pt; color: #a1a1aa; padding: 4px 10px;")
        b_cmd.clicked.connect(self._open_command_palette)
        nl.addWidget(b_cmd)

        self.account_combo = QComboBox()
        self.account_combo.setEditable(True)
        self.account_combo.addItems(["NEXUS_PLAYER", "HorizonKnight", "Player"])
        self.account_combo.setMinimumWidth(145)
        self.account_combo.currentTextChanged.connect(self._update_greeting)
        nl.addWidget(self.account_combo)

        outer.addWidget(top_nav)

        # ================= MAIN STACKED PAGES =================
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_noctra_home())

        self.inst_page = InstancesPage(lambda: self.profiles, lambda: self.active_idx, self._set_idx_only)
        self.inst_page.profiles_changed.connect(self.reload_profiles)
        self.stack.addWidget(self.inst_page)

        self.mods_page = ContentBrowserPage("mod", "mods", "MODS", "mods", self._active_prof)
        self.mods_page.content_changed.connect(self.reload_profiles)
        self.stack.addWidget(self.mods_page)

        self.shaders_page = ContentBrowserPage("shader", "shaderpacks", "SHADERS & PACKS", "shaders", self._active_prof)
        self.shaders_page.content_changed.connect(self.reload_profiles)
        self.stack.addWidget(self.shaders_page)

        self.stack.addWidget(self._build_multiplayer_page())

        if ServerStudioWidget:
            self.server_studio = ServerStudioWidget()
            self.server_studio.join_local_server.connect(self._join_hosted_server)
            self.stack.addWidget(self.server_studio)
        else:
            self.stack.addWidget(QWidget())

        self.perf_page = PerformanceLabPage(self._active_prof, self.reload_profiles)
        self.stack.addWidget(self.perf_page)

        self.bkp_page = BackupsCrashPage(self._active_prof)
        self.stack.addWidget(self.bkp_page)

        self.acc_page = AccountsSkinsPage(lambda: self.account_combo, self._active_prof)
        self.stack.addWidget(self.acc_page)

        self.settings_page = SettingsStudioPage()
        self.settings_page.theme_applied.connect(self.setStyleSheet)
        self.stack.addWidget(self.settings_page)

        outer.addWidget(self.stack, 1)
        self.switch_page(0)

    # ================= NOCTRA-INSPIRED HOME + RIGHT PANEL =================
    def _build_noctra_home(self) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        # Left/Center Main Content
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(28, 22, 24, 18)
        cl.setSpacing(16)

        # Greeting Row
        self.greeting_lbl = QLabel("Good to see you, <b>NEXUS_PLAYER</b>")
        self.greeting_lbl.setStyleSheet("font-size: 13pt; color: #e4e4e7;")
        cl.addWidget(self.greeting_lbl)

        # Noctra Twilight Hero Banner
        hero = QFrame()
        hero.setObjectName("NoctraHero")
        hl = QVBoxLayout(hero)
        hl.setAlignment(Qt.AlignCenter)
        hl.setContentsMargins(24, 28, 24, 24)
        hl.setSpacing(10)

        self.hero_play_btn = QPushButton("  LAUNCH")
        self.hero_play_btn.setIcon(make_vector_icon("play", "#041311", 20))
        self.hero_play_btn.setIconSize(QSize(20, 20))
        self.hero_play_btn.setObjectName("NoctraLaunchBtn")
        self.hero_play_btn.setMinimumWidth(260)
        self.hero_play_btn.setCursor(Qt.PointingHandCursor)
        self.hero_play_btn.clicked.connect(self.start_game)
        hl.addWidget(self.hero_play_btn, 0, Qt.AlignCenter)

        self.hero_sub_lbl = QLabel("Fabric 1.21.11")
        self.hero_sub_lbl.setAlignment(Qt.AlignCenter)
        self.hero_sub_lbl.setStyleSheet("color: #d4d4d8; font-size: 9pt; font-weight: 600;")
        hl.addWidget(self.hero_sub_lbl)

        # CHANGE VERSION Bar + Direct Server IP:Custom Input
        sub_row = QHBoxLayout()
        sub_row.setAlignment(Qt.AlignCenter)
        sub_row.setSpacing(10)

        b_chg_ver = QPushButton("CHANGE VERSION")
        b_chg_ver.setObjectName("SubVersionBar")
        b_chg_ver.clicked.connect(lambda: self.switch_page(1))
        sub_row.addWidget(b_chg_ver)

        self.home_ip_input = QLineEdit()
        self.home_ip_input.setPlaceholderText("ServerIP:Custom (e.g. horizon:custom or 127.0.0.1:25565)")
        self.home_ip_input.setMinimumWidth(290)
        self.home_ip_input.returnPressed.connect(self.start_game)
        sub_row.addWidget(self.home_ip_input)

        hl.addLayout(sub_row)
        cl.addWidget(hero)

        # Bento Grid Row (LATEST PROFILES | CHANGELOG | VERSION READY)
        bento = QHBoxLayout()
        bento.setSpacing(14)

        # Card 1: LATEST PROFILES
        c_prof = QFrame()
        c_prof.setObjectName("GlassCard")
        pl = QVBoxLayout(c_prof)
        pl.addWidget(QLabel("<span style='font-size:8pt; font-weight:800; color:#a1a1aa; letter-spacing:1px;'>LATEST PROFILES</span>"))
        self.latest_profs_box = QVBoxLayout()
        self.latest_profs_box.setSpacing(6)
        pl.addLayout(self.latest_profs_box)
        pl.addStretch()
        bento.addWidget(c_prof, 1)

        # Card 2: CHANGELOG
        c_log = QFrame()
        c_log.setObjectName("GlassCard")
        ll = QVBoxLayout(c_log)
        ll.addWidget(QLabel("<span style='font-size:8pt; font-weight:800; color:#a1a1aa; letter-spacing:1px;'>NEXUS CHANGELOG</span>"))
        ll.addWidget(QLabel("<b>v6.0 Noctra Minimalist Engine</b>"))
        desc_c = QLabel("• PaperMC Fill v3 Server Studio\n• Modrinth v2 1-Click Installer\n• OpenGL GPU MESA_GLTHREAD\n• Offline UUIDv3 Auth Ready")
        desc_c.setStyleSheet("color: #a1a1aa; font-size: 8.5pt;")
        ll.addWidget(desc_c)
        ll.addStretch()
        bento.addWidget(c_log, 1)

        # Card 3: VERSION READY BADGE (Like '26.1 Ready in Noctra')
        c_ver = QFrame()
        c_ver.setObjectName("GlassCard")
        vl_card = QVBoxLayout(c_ver)
        vl_card.setAlignment(Qt.AlignCenter)
        tag_new = QLabel("ACTIVE BUILD")
        tag_new.setStyleSheet("background-color: #14532d; color: #4ade80; font-size: 7.5pt; font-weight: 800; padding: 2px 8px; border-radius: 4px;")
        vl_card.addWidget(tag_new, 0, Qt.AlignCenter)

        self.big_ver_lbl = QLabel("1.21.11")
        self.big_ver_lbl.setStyleSheet("font-size: 26pt; font-weight: 900; color: #4ade80; letter-spacing: 1px;")
        vl_card.addWidget(self.big_ver_lbl, 0, Qt.AlignCenter)

        sub_rdy = QLabel("Ready in NEXUS MC")
        sub_rdy.setStyleSheet("color: #a1a1aa; font-size: 8.5pt;")
        vl_card.addWidget(sub_rdy, 0, Qt.AlignCenter)

        b_fps = QPushButton("Install FPS Stack")
        b_fps.setObjectName("CardLaunchBtn")
        b_fps.clicked.connect(self._quick_install_fps)
        vl_card.addWidget(b_fps)
        bento.addWidget(c_ver, 1)

        cl.addLayout(bento)

        # Live Launch Console
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(115)
        self.console.setFont(QFont("Monospace", 8))
        self.console.setPlaceholderText("Launch & Modrinth logs appear here...")
        cl.addWidget(self.console)

        row.addWidget(center, 1)

        # Right Sidebar: Hosted Servers & Quick Tuning (Like Noctra Friends Panel)
        right = QFrame()
        right.setObjectName("RightSidebar")
        right.setFixedWidth(285)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(16, 18, 16, 16)
        rl.setSpacing(12)

        rl.addWidget(QLabel("<b>SERVER STUDIO STATUS</b>"))
        srv_card = QFrame()
        srv_card.setObjectName("GlassCard")
        sl = QVBoxLayout(srv_card)
        self.side_srv_status = QLabel("Local Server: OFFLINE")
        self.side_srv_status.setStyleSheet("font-weight: 700; color: #a1a1aa;")
        sl.addWidget(self.side_srv_status)

        b_open_studio = QPushButton("Open Server Studio")
        b_open_studio.setObjectName("CardLaunchBtn")
        b_open_studio.clicked.connect(lambda: self.switch_page(5))
        sl.addWidget(b_open_studio)
        rl.addWidget(srv_card)

        # Quick Memory Slider
        rl.addWidget(QLabel("<b>ALLOCATED MEMORY</b>"))
        mem_card = QFrame()
        mem_card.setObjectName("GlassCard")
        ml = QVBoxLayout(mem_card)
        self.mem_lbl = QLabel("4096 MB (4 GB)")
        self.mem_lbl.setStyleSheet("color: #2dd4bf; font-weight: bold;")
        ml.addWidget(self.mem_lbl)
        self.mem_slider = QSlider(Qt.Horizontal)
        self.mem_slider.setRange(1, 12)
        self.mem_slider.setValue(4)
        self.mem_slider.valueChanged.connect(self._on_mem_changed)
        ml.addWidget(self.mem_slider)
        rl.addWidget(mem_card)

        rl.addStretch()
        self.hw_lbl = QLabel("Linux Desktop • Multi-Core CPU • Hardware Accelerated")
        self.hw_lbl.setStyleSheet("color: #52525b; font-size: 8pt;")
        rl.addWidget(self.hw_lbl)

        row.addWidget(right)
        return w

    def _build_multiplayer_page(self) -> QWidget:
        from PyQt5.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(24, 20, 24, 20)
        top = QFrame()
        top.setObjectName("GlassCard")
        tl = QHBoxLayout(top)
        self.mp_name_in = QLineEdit()
        self.mp_name_in.setPlaceholderText("Server Name")
        self.mp_ip_in = QLineEdit()
        self.mp_ip_in.setPlaceholderText("ServerIP:Custom (e.g. horizon:custom or 127.0.0.1:25565)")
        b_add = QPushButton("Add Server")
        b_add.setObjectName("CardLaunchBtn")
        b_add.clicked.connect(self._mp_add)
        tl.addWidget(self.mp_name_in)
        tl.addWidget(self.mp_ip_in)
        tl.addWidget(b_add)
        vl.addWidget(top)

        self.mp_servers = [("Horizon Local", "127.0.0.1:25565")]
        self.mp_tbl = QTableWidget(0, 4)
        self.mp_tbl.setHorizontalHeaderLabels(["Server", "Address", "Ping", "Players"])
        self.mp_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        vl.addWidget(self.mp_tbl, 1)

        row = QHBoxLayout()
        b_ping = QPushButton("Ping All")
        b_ping.clicked.connect(self._mp_ping)
        b_join = QPushButton("Connect & Join")
        b_join.setObjectName("CardLaunchBtn")
        b_join.clicked.connect(self._mp_join)
        row.addWidget(b_ping)
        row.addWidget(b_join)
        vl.addLayout(row)
        self._mp_sync()
        return w

    def _mp_sync(self):
        from PyQt5.QtWidgets import QTableWidgetItem
        self.mp_tbl.setRowCount(len(self.mp_servers))
        for r, (nm, ip) in enumerate(self.mp_servers):
            self.mp_tbl.setItem(r, 0, QTableWidgetItem(nm))
            self.mp_tbl.setItem(r, 1, QTableWidgetItem(ip))
            self.mp_tbl.setItem(r, 2, QTableWidgetItem("Ready"))
            self.mp_tbl.setItem(r, 3, QTableWidgetItem("-"))

    def _mp_add(self):
        ip = self.mp_ip_in.text().strip()
        if ip:
            self.mp_servers.append((self.mp_name_in.text().strip() or "Server", ip))
            self._mp_sync()

    def _mp_ping(self):
        from PyQt5.QtWidgets import QTableWidgetItem
        for r, (_, ip) in enumerate(self.mp_servers):
            target = "127.0.0.1:25565" if ip.lower().endswith(":custom") else ip
            try:
                res = ping_mc_server(target)
                self.mp_tbl.setItem(r, 2, QTableWidgetItem(f"ONLINE ({res['latency_ms']} ms)"))
                self.mp_tbl.setItem(r, 3, QTableWidgetItem(res["players"]))
            except Exception:
                self.mp_tbl.setItem(r, 2, QTableWidgetItem("OFFLINE"))
                self.mp_tbl.setItem(r, 3, QTableWidgetItem("0/0"))

    def _mp_join(self):
        r = self.mp_tbl.currentRow()
        if r >= 0 and self.profiles:
            ip = self.mp_tbl.item(r, 1).text()
            self.home_ip_input.setText(ip)
            self.start_game()

    # ================= STATE & HANDLERS =================
    def switch_page(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.top_btns):
            b.setChecked(i == idx)
        if idx == 1:
            self.inst_page.sync_view()
        elif idx == 2:
            self.mods_page.refresh_local()
        elif idx == 3:
            self.shaders_page.refresh_local()
        elif idx == 7:
            self.bkp_page.refresh_all()
        elif idx == 8:
            self.acc_page.sync_accounts()
        cur_w = self.stack.currentWidget()
        if cur_w:
            fade_in_widget(cur_w, 160)

    def _set_idx_only(self, idx: int):
        self.active_idx = idx

    def _active_prof(self):
        return self.profiles[self.active_idx] if self.profiles else None

    def reload_profiles(self):
        self.profiles = load_profiles()
        if not self.profiles:
            return
        self.active_idx = min(self.active_idx, len(self.profiles) - 1)
        p = self.profiles[self.active_idx]

        self.hero_sub_lbl.setText(f"{p.loader.capitalize()} {p.mc_version} • {p.name}")
        self.big_ver_lbl.setText(p.mc_version)
        self.mem_slider.setValue(max(1, min(12, p.max_ram_mb // 1024)))
        if p.server_address:
            self.home_ip_input.setText(p.server_address)

        while self.latest_profs_box.count():
            item = self.latest_profs_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for idx, prof in enumerate(self.profiles[:3]):
            btn = QPushButton(f"{'● ' if idx == self.active_idx else ''}{prof.name} ({prof.mc_version})")
            btn.setStyleSheet("text-align: left; padding: 7px 10px;")
            btn.clicked.connect(lambda checked, i=idx: self._select_prof(i))
            self.latest_profs_box.addWidget(btn)

    def _select_prof(self, idx: int):
        self.active_idx = idx
        self.reload_profiles()

    def _update_greeting(self, user: str):
        self.greeting_lbl.setText(f"Good to see you, <b>{user or 'NEXUS_PLAYER'}</b>")

    def _on_mem_changed(self, gb: int):
        self.mem_lbl.setText(f"{gb * 1024} MB ({gb} GB)")
        if self.profiles:
            p = self.profiles[self.active_idx]
            p.max_ram_mb = gb * 1024
            save_profile(p)

    def _poll_status(self):
        try:
            res = ping_mc_server("127.0.0.1:25565", timeout=0.8)
            self.side_srv_status.setText(f"Local Server: ONLINE ({res['players']})")
            self.side_srv_status.setStyleSheet("font-weight: 700; color: #4ade80;")
        except Exception:
            self.side_srv_status.setText("Local Server: OFFLINE")
            self.side_srv_status.setStyleSheet("font-weight: 700; color: #a1a1aa;")

    def _quick_install_fps(self):
        if not self.profiles:
            return
        p = self.profiles[self.active_idx]
        self.console.append(f"[NEXUS] Installing Fabric API + Sodium + Lithium for {p.mc_version}...")
        for slug in ("fabric-api", "sodium", "lithium", "ferrite-core"):
            try:
                fn = install_project_latest(slug, p.game_dir / "mods", mc_version=p.mc_version, loader=p.loader)
                self.console.append(f"  Installed {fn}")
            except Exception as exc:
                self.console.append(f"  Skipped {slug}: {exc}")

    def _open_command_palette(self):
        dlg = CommandPaletteDialog(self)
        dlg.action_triggered.connect(self._handle_palette_cmd)
        dlg.exec_()

    def _handle_palette_cmd(self, code: str):
        if code == "launch_game":
            self.start_game()
        elif code.startswith("page:"):
            self.switch_page(int(code.split(":")[1]))

    def _join_hosted_server(self, addr: str, mc_ver: str):
        if self.profiles:
            p = self.profiles[self.active_idx]
            p.server_address = addr
            p.mc_version = mc_ver
            save_profile(p)
            self.home_ip_input.setText(addr)
            self.reload_profiles()
            self.start_game()

    def start_game(self):
        if not self.profiles or (self.worker and self.worker.isRunning()):
            return
        p = self.profiles[self.active_idx]
        raw_addr = self.home_ip_input.text().strip()
        if raw_addr.lower().endswith(":custom"):
            port = "25565"
            if hasattr(self, "server_studio") and self.server_studio.current_server():
                port = str(self.server_studio.current_server().port)
            raw_addr = f"127.0.0.1:{port}"
        p.server_address = raw_addr
        save_profile(p)

        self.switch_page(0)
        self.console.clear()
        self.hero_play_btn.setEnabled(False)
        self.hero_play_btn.setText("  LAUNCHING...")
        self.worker = LaunchWorker(p, self.account_combo.currentText())
        self.worker.log_line.connect(self.console.append)
        self.worker.finished_code.connect(self._on_exit)
        self.worker.start()

    def _on_exit(self, code: int):
        self.hero_play_btn.setEnabled(True)
        self.hero_play_btn.setText("  LAUNCH")
        self.console.append(f"[NEXUS] Exited with code {code}.")
