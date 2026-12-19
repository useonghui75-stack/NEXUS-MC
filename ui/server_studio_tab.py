"""NEXUS MC SERVER STUDIO — Full Local Server Creation, Control Panel, Live Console & Addon Manager."""
import json
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil
from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QTextCursor
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.java_manager import detect_java_installations, pick_best_java
from core.server_studio import (
    ServerConfig,
    create_server_backup,
    delete_server,
    get_folder_size_mb,
    install_server_addon,
    load_servers,
    provision_server,
    save_server_meta,
    search_server_addons,
    write_server_properties,
)


class ProvisionWorker(QThread):
    log_msg = pyqtSignal(str)
    done = pyqtSignal(bool, str)

    def __init__(self, cfg: ServerConfig):
        super().__init__()
        self.cfg = cfg

    def run(self):
        try:
            provision_server(self.cfg, self.log_msg.emit)
            self.done.emit(True, f"Server '{self.cfg.name}' is ready!")
        except Exception as exc:
            self.log_msg.emit(f"[ERROR] {exc}")
            self.done.emit(False, str(exc))


class ServerProcessWorker(QThread):
    log_line = pyqtSignal(str)
    stopped = pyqtSignal(int)

    def __init__(self, cfg: ServerConfig):
        super().__init__()
        self.cfg = cfg
        self.proc: subprocess.Popen | None = None
        self.start_ts = time.time()

    def run(self):
        jar = self.cfg.server_dir / "server.jar"
        if not jar.exists():
            self.log_line.emit("[ERROR] server.jar missing! Click 'Re-Provision / Repair Jar' first.")
            self.stopped.emit(-1)
            return

        java_bin = pick_best_java(21, self.cfg.java_path)
        cmd = [
            java_bin,
            "-Xms1024M",
            f"-Xmx{self.cfg.ram_mb}M",
            "-XX:+UseG1GC",
            "-XX:+ParallelRefProcEnabled",
            "-XX:MaxGCPauseMillis=200",
            "-jar",
            "server.jar",
            "nogui",
        ]
        self.log_line.emit(f"[NEXUS-STUDIO] Booting {self.cfg.software} {self.cfg.mc_version} on port {self.cfg.port}...")
        self.log_line.emit(f"[NEXUS-STUDIO] Command: {' '.join(cmd)}")
        self.start_ts = time.time()

        try:
            self.proc = subprocess.Popen(
                cmd,
                cwd=str(self.cfg.server_dir),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert self.proc.stdout is not None
            for line in self.proc.stdout:
                self.log_line.emit(line.rstrip())
            code = self.proc.wait()
            self.stopped.emit(code)
        except Exception as exc:
            self.log_line.emit(f"[ERROR] Server process crashed: {exc}")
            self.stopped.emit(-1)

    def send_command(self, command: str) -> bool:
        if self.proc and self.proc.poll() is None and self.proc.stdin:
            try:
                self.proc.stdin.write(command.strip() + "\n")
                self.proc.stdin.flush()
                return True
            except Exception:
                return False
        return False

    def kill_hard(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()


class CommandInput(QLineEdit):
    """Console command bar with Up/Down command history."""
    def __init__(self, on_submit):
        super().__init__()
        self.history: list[str] = []
        self.hist_idx = 0
        self.on_submit = on_submit
        self.returnPressed.connect(self._handle_enter)

    def _handle_enter(self):
        txt = self.text().strip()
        if txt:
            self.history.append(txt)
            self.hist_idx = len(self.history)
            self.clear()
            self.on_submit(txt)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Up and self.history:
            self.hist_idx = max(0, self.hist_idx - 1)
            self.setText(self.history[self.hist_idx])
        elif event.key() == Qt.Key_Down and self.history:
            self.hist_idx = min(len(self.history), self.hist_idx + 1)
            self.setText(self.history[self.hist_idx] if self.hist_idx < len(self.history) else "")
        else:
            super().keyPressEvent(event)


class ServerStudioWidget(QWidget):
    join_local_server = pyqtSignal(str, str)  # (host:port, mc_version)

    def __init__(self):
        super().__init__()
        self.servers: list[ServerConfig] = []
        self.workers: dict[str, ServerProcessWorker] = {}
        self.prov_worker: ProvisionWorker | None = None
        self.log_buffers: dict[str, list[str]] = {}
        self.pending_restart: str | None = None

        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self._poll_server_metrics)
        self.monitor_timer.start(1500)

        self._build_ui()
        self.reload_servers()

    def _build_ui(self):
        root = QHBoxLayout(self)

        # Left Sidebar: Created Servers List
        left = QFrame()
        left.setObjectName("Card")
        left.setFixedWidth(260)
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>MY MINECRAFT SERVERS</b>"))
        self.lbl_fleet_summary = QLabel("Total: 0 | Running: 0 | RAM: 0 MB")
        self.lbl_fleet_summary.setStyleSheet("color: #22d3ee; font-size: 8.5pt; font-weight: bold;")
        ll.addWidget(self.lbl_fleet_summary)

        self.srv_list = QListWidget()
        self.srv_list.currentRowChanged.connect(self._on_select_server)
        ll.addWidget(self.srv_list, 1)

        b_new = QPushButton("✨ + Create New Server")
        b_new.setObjectName("LaunchBtn")
        b_new.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        ll.addWidget(b_new)

        b_clean = QPushButton("Cleanup Empty Servers")
        b_clean.clicked.connect(self._cleanup_empty_servers)
        ll.addWidget(b_clean)
        b_del = QPushButton("Delete Selected Server")
        b_del.clicked.connect(self._delete_current_server)
        ll.addWidget(b_del)

        root.addWidget(left)

        # Right Workspace: Multi-Tab Server Studio
        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_wizard(), "✨ 1. Create Server Wizard")
        self.tabs.addTab(self._tab_control_panel(), "🎛️ 2. Control Panel & Console")
        self.tabs.addTab(self._tab_addons(), "🧩 3. Plugins & Server Mods")
        self.tabs.addTab(self._tab_players_settings(), "👥 4. Players & server.properties")
        root.addWidget(self.tabs, 1)

    # ---------------- TAB 0: SERVER CREATION WIZARD ----------------
    def _tab_wizard(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)

        form_card = QFrame()
        form_card.setObjectName("Card")
        fl = QFormLayout(form_card)

        self.wiz_name = QLineEdit("Horizon SMP Server")
        self.wiz_name.textChanged.connect(self._update_wizard_preview)
        fl.addRow("Server Name:", self.wiz_name)

        self.wiz_motd = QLineEdit("§b⚡ NEXUS MC §7| §fCustom Survival & SMP")
        self.wiz_motd.textChanged.connect(self._update_wizard_preview)
        fl.addRow("Server Description (MOTD):", self.wiz_motd)

        self.wiz_version = QComboBox()
        self.wiz_version.setEditable(True)
        self.wiz_version.addItems(["1.21.11", "1.21.4", "1.21.1", "1.20.4", "1.20.1", "1.18.2", "1.16.5", "1.12.2", "1.8.9"])
        self.wiz_version.currentTextChanged.connect(self._update_wizard_preview)
        fl.addRow("Minecraft Version:", self.wiz_version)

        self.wiz_software = QComboBox()
        self.wiz_software.addItems(["Paper", "Purpur", "Fabric", "Vanilla"])
        self.wiz_software.currentTextChanged.connect(self._update_wizard_preview)
        fl.addRow("Server Software:", self.wiz_software)

        self.wiz_ram = QSpinBox()
        self.wiz_ram.setRange(1024, 14336)
        self.wiz_ram.setSingleStep(512)
        self.wiz_ram.setValue(4096)
        self.wiz_ram.valueChanged.connect(self._update_wizard_preview)
        fl.addRow("Server RAM (MB):", self.wiz_ram)

        self.wiz_bind_ip = QLineEdit("0.0.0.0")
        self.wiz_bind_ip.setPlaceholderText("e.g. 0.0.0.0 (All Interfaces), 127.0.0.1, or custom LAN IP")
        self.wiz_bind_ip.textChanged.connect(self._update_wizard_preview)
        fl.addRow("Server IP (server-ip):", self.wiz_bind_ip)

        self.wiz_port = QSpinBox()
        self.wiz_port.setRange(1024, 65535)
        self.wiz_port.setValue(25565)
        self.wiz_port.valueChanged.connect(self._update_wizard_preview)
        fl.addRow("Server Port:", self.wiz_port)

        self.wiz_max_players = QSpinBox()
        self.wiz_max_players.setRange(1, 500)
        self.wiz_max_players.setValue(25)
        fl.addRow("Max Player Slots:", self.wiz_max_players)

        self.wiz_gamemode = QComboBox()
        self.wiz_gamemode.addItems(["survival", "creative", "adventure", "spectator"])
        fl.addRow("Default Game Mode:", self.wiz_gamemode)

        self.wiz_difficulty = QComboBox()
        self.wiz_difficulty.addItems(["normal", "hard", "easy", "peaceful"])
        fl.addRow("Difficulty:", self.wiz_difficulty)

        self.wiz_world_type = QComboBox()
        self.wiz_world_type.addItems(["minecraft:normal", "minecraft:flat", "minecraft:large_biomes", "minecraft:amplified"])
        fl.addRow("World Type:", self.wiz_world_type)

        self.wiz_seed = QLineEdit()
        self.wiz_seed.setPlaceholderText("Leave blank for random world seed")
        fl.addRow("World Seed:", self.wiz_seed)

        dist_row = QHBoxLayout()
        self.wiz_view = QSpinBox()
        self.wiz_view.setRange(3, 32)
        self.wiz_view.setValue(10)
        self.wiz_sim = QSpinBox()
        self.wiz_sim.setRange(3, 32)
        self.wiz_sim.setValue(8)
        dist_row.addWidget(QLabel("View:"))
        dist_row.addWidget(self.wiz_view)
        dist_row.addWidget(QLabel("Sim:"))
        dist_row.addWidget(self.wiz_sim)
        fl.addRow("Chunk Distances:", dist_row)

        flags_row = QHBoxLayout()
        self.wiz_pvp = QCheckBox("PvP Enabled")
        self.wiz_pvp.setChecked(True)
        self.wiz_online = QCheckBox("Premium Online-Mode (Uncheck for Cracked)")
        self.wiz_online.setChecked(False)
        self.wiz_whitelist = QCheckBox("Whitelist")
        flags_row.addWidget(self.wiz_pvp)
        flags_row.addWidget(self.wiz_online)
        flags_row.addWidget(self.wiz_whitelist)
        fl.addRow("Rules & Access:", flags_row)

        layout.addWidget(form_card, 3)

        # Live Configuration Preview + Massive CREATE SERVER Button
        prev_card = QFrame()
        prev_card.setObjectName("Card")
        pl = QVBoxLayout(prev_card)
        pl.addWidget(QLabel("<b>⚡ LIVE SERVER BLUEPRINT PREVIEW</b>"))
        self.wiz_preview = QTextEdit()
        self.wiz_preview.setReadOnly(True)
        self.wiz_preview.setFont(QFont("Monospace", 9))
        pl.addWidget(self.wiz_preview, 1)

        self.btn_create_srv = QPushButton("🚀 CREATE & DOWNLOAD SERVER")
        self.btn_create_srv.setObjectName("LaunchBtn")
        self.btn_create_srv.clicked.connect(self._create_server_action)
        pl.addWidget(self.btn_create_srv)

        layout.addWidget(prev_card, 2)
        self._update_wizard_preview()
        return w

    def _update_wizard_preview(self):
        mode_str = "Premium Mojang Auth" if self.wiz_online.isChecked() else "Cracked / Offline Allowed (online-mode=false)"
        self.wiz_preview.setPlainText(
            f"SERVER NAME  : {self.wiz_name.text()}\n"
            f"SOFTWARE     : {self.wiz_software.currentText()} ({self.wiz_version.currentText()})\n"
            f"BIND IP:PORT : {self.wiz_bind_ip.text().strip() or '0.0.0.0'}:{self.wiz_port.value()}\n"
            f"MEMORY       : {self.wiz_ram.value()} MB Dedicated Heap\n"
            f"AUTH MODE    : {mode_str}\n"
            f"GAMEMODE     : {self.wiz_gamemode.currentText()} / {self.wiz_difficulty.currentText()}\n"
            f"MOTD         : {self.wiz_motd.text()}\n\n"
            f"[AUTO-PROVISIONING PIPELINE]\n"
            f"1. Creates isolated server directory\n"
            f"2. Downloads official {self.wiz_software.currentText()} server.jar\n"
            f"3. Accepts EULA (eula=true)\n"
            f"4. Generates tuned server.properties & start.sh"
        )

    # ---------------- TAB 1: SERVER CONTROL PANEL & CONSOLE ----------------
    def _tab_control_panel(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)

        # Telemetry Header Cards
        stat_grid = QGridLayout()
        self.lbl_srv_status = QLabel("STATUS: OFFLINE")
        self.lbl_srv_status.setStyleSheet("font-size: 11pt; font-weight: 900;")
        self.lbl_srv_meta = QLabel("Software: - | Port: -")
        self.lbl_srv_cpu_ram = QLabel("CPU: 0% | RAM: 0 MB")
        self.lbl_srv_disk_up = QLabel("Disk: 0 MB | Uptime: 00:00:00")

        for idx, lbl in enumerate((self.lbl_srv_status, self.lbl_srv_meta, self.lbl_srv_cpu_ram, self.lbl_srv_disk_up)):
            box = QFrame()
            box.setObjectName("SubCard")
            bl = QVBoxLayout(box)
            bl.addWidget(lbl)
            stat_grid.addWidget(box, 0, idx)
        vl.addLayout(stat_grid)

        # Primary Power & Management Controls
        ctrl_row = QHBoxLayout()
        b_start = QPushButton("▶ START SERVER")
        b_start.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold;")
        b_start.clicked.connect(self._start_current_server)

        b_stop = QPushButton("⏹ STOP SERVER")
        b_stop.clicked.connect(self._stop_current_server)

        b_restart = QPushButton("🔄 RESTART")
        b_restart.clicked.connect(self._restart_current_server)

        b_kill = QPushButton("💀 KILL")
        b_kill.setStyleSheet("background-color: #dc2626; color: white;")
        b_kill.clicked.connect(self._kill_current_server)

        b_backup = QPushButton("📦 BACKUP")
        b_backup.clicked.connect(self._backup_current_server)

        b_files = QPushButton("📂 FILES")
        b_files.clicked.connect(self._open_current_server_folder)

        b_tun = QPushButton("PUBLIC TUNNEL")
        b_tun.clicked.connect(self._launch_public_tunnel)
        ctrl_row.addWidget(b_tun)
        b_join = QPushButton("JOIN LOCAL SERVER")
        b_join.setObjectName("LaunchBtn")
        b_join.clicked.connect(self._emit_join_server)

        for b in (b_start, b_stop, b_restart, b_kill, b_backup, b_files, b_join):
            ctrl_row.addWidget(b)
        vl.addLayout(ctrl_row)

        gr_row = QHBoxLayout()
        gr_row.addWidget(QLabel("<b>Quick Gamerules:</b>"))
        for label, cmd in [
            ("Keep Inventory ON", "gamerule keepInventory true"),
            ("Keep Inventory OFF", "gamerule keepInventory false"),
            ("Always Day", "gamerule doDaylightCycle false"),
            ("Save All Worlds", "save-all"),
        ]:
            gb = QPushButton(label)
            gb.clicked.connect(lambda checked, c=cmd: self._send_console_command(c))
            gr_row.addWidget(gb)
        vl.addLayout(gr_row)

        # Live Console Toolbar
        con_bar = QHBoxLayout()
        con_bar.addWidget(QLabel("<b>LIVE SERVER CONSOLE</b>"))
        self.log_search = QLineEdit()
        self.log_search.setPlaceholderText("Filter console logs...")
        self.log_search.textChanged.connect(self._rerender_console)
        b_copy = QPushButton("Copy Logs")
        b_copy.clicked.connect(lambda: self.srv_console.selectAll() or self.srv_console.copy())
        b_clear = QPushButton("Clear")
        b_clear.clicked.connect(self._clear_current_logs)
        con_bar.addWidget(self.log_search, 1)
        con_bar.addWidget(b_copy)
        con_bar.addWidget(b_clear)
        vl.addLayout(con_bar)

        self.srv_console = QTextEdit()
        self.srv_console.setReadOnly(True)
        self.srv_console.setFont(QFont("Monospace", 9))
        vl.addWidget(self.srv_console, 1)

        cmd_row = QHBoxLayout()
        cmd_row.addWidget(QLabel(">"))
        self.cmd_input = CommandInput(self._send_console_command)
        self.cmd_input.setPlaceholderText("Enter server command (e.g. op Player, gamemode creative Player, whitelist add Player, say Hello)...")
        b_send = QPushButton("Send")
        b_send.clicked.connect(self.cmd_input._handle_enter)
        cmd_row.addWidget(self.cmd_input, 1)
        cmd_row.addWidget(b_send)
        vl.addLayout(cmd_row)

        return w

    # ---------------- TAB 2: PLUGINS & MODDED SERVER MANAGER ----------------
    def _tab_addons(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)

        top = QHBoxLayout()
        self.addon_query = QLineEdit()
        self.addon_query.setPlaceholderText("Search Modrinth server plugins/mods (e.g. EssentialsX, LuckPerms, ViaVersion, Lithium, FerriteCore)...")
        self.addon_query.returnPressed.connect(self._search_addons)
        b_find = QPushButton("🔍 Search Addons")
        b_find.clicked.connect(self._search_addons)
        top.addWidget(self.addon_query, 1)
        top.addWidget(b_find)
        vl.addLayout(top)

        split = QHBoxLayout()
        left = QFrame()
        left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>MODRINTH SERVER REPOSITORY</b>"))
        self.addon_table = QTableWidget(0, 3)
        self.addon_table.setHorizontalHeaderLabels(["Addon Name", "Downloads", "Slug"])
        self.addon_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        ll.addWidget(self.addon_table)
        b_inst = QPushButton("Install Selected to Server")
        b_pack = QPushButton("1-Click Essentials + LuckPerms + ViaVersion")
        b_pack.setObjectName("CardLaunchBtn")
        b_pack.clicked.connect(self._install_essential_plugin_pack)
        ll.addWidget(b_pack)
        b_inst.clicked.connect(self._install_selected_addon)
        ll.addWidget(b_inst)
        split.addWidget(left, 3)

        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("<b>INSTALLED SERVER PLUGINS / MODS</b>"))
        self.installed_addons_list = QListWidget()
        rl.addWidget(self.installed_addons_list)
        r_btns = QHBoxLayout()
        b_tog = QPushButton("Enable / Disable")
        b_tog.clicked.connect(self._toggle_server_addon)
        b_del = QPushButton("Remove")
        b_del.clicked.connect(self._delete_server_addon)
        r_btns.addWidget(b_tog)
        r_btns.addWidget(b_del)
        rl.addLayout(r_btns)
        split.addWidget(right, 2)

        vl.addLayout(split, 1)
        return w

    # ---------------- TAB 3: PLAYERS & SERVER.PROPERTIES ----------------
    def _tab_players_settings(self) -> QWidget:
        w = QWidget()
        hl = QHBoxLayout(w)

        # Left: Quick Player Actions (OP, Whitelist, Kick, Ban via live console)
        p_card = QFrame()
        p_card.setObjectName("Card")
        pl = QVBoxLayout(p_card)
        pl.addWidget(QLabel("<b>PLAYER & WHITELIST MANAGER</b>"))
        self.player_target_edit = QLineEdit()
        self.player_target_edit.setPlaceholderText("Enter Minecraft Username...")
        pl.addWidget(self.player_target_edit)

        for label, cmd_tpl in [
            ("👑 Grant Operator (OP)", "op {user}"),
            ("🔽 Remove Operator (DEOP)", "deop {user}"),
            ("✅ Add to Whitelist", "whitelist add {user}"),
            ("❌ Remove from Whitelist", "whitelist remove {user}"),
            ("🥾 Kick Player", "kick {user} Kicked by NEXUS Server Studio"),
            ("🔨 Ban Player", "ban {user} Banned by NEXUS Server Studio"),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked, tpl=cmd_tpl: self._run_player_action(tpl))
            pl.addWidget(btn)
        pl.addStretch()
        hl.addWidget(p_card, 1)

        # Right: Live server.properties editor
        s_card = QFrame()
        s_card.setObjectName("Card")
        sl = QVBoxLayout(s_card)
        sl.addWidget(QLabel("<b>DIRECT server.properties EDITOR</b>"))
        self.props_editor = QTextEdit()
        self.props_editor.setFont(QFont("Monospace", 9))
        sl.addWidget(self.props_editor, 1)
        b_save_props = QPushButton("💾 Save server.properties")
        b_save_props.clicked.connect(self._save_raw_properties)
        sl.addWidget(b_save_props)
        hl.addWidget(s_card, 2)
        return w

    # ---------------- HANDLERS ----------------
    def reload_servers(self, select_idx: int = 0):
        self.servers = load_servers()
        self.srv_list.clear()
        running_cnt = sum(1 for s in self.servers if s.id in self.workers and self.workers[s.id].isRunning())
        tot_ram = sum(s.ram_mb for s in self.servers)
        if hasattr(self, 'lbl_fleet_summary'):
            self.lbl_fleet_summary.setText(f'Total: {len(self.servers)} | Live: {running_cnt} | Alloc: {tot_ram} MB')
        for s in self.servers:
            running = s.id in self.workers and self.workers[s.id].isRunning()
            badge = "🟢" if running else "⚫"
            self.srv_list.addItem(f"{badge} {s.name} [{s.software} {s.mc_version}]")
        if self.servers:
            self.srv_list.setCurrentRow(min(select_idx, len(self.servers) - 1))

    def current_server(self) -> ServerConfig | None:
        row = self.srv_list.currentRow()
        return self.servers[row] if 0 <= row < len(self.servers) else None

    def _on_select_server(self, row: int):
        if 0 <= row < len(self.servers):
            s = self.servers[row]
            self.lbl_srv_meta.setText(f"{s.software} {s.mc_version} | {s.bind_ip}:{s.port}")
            if hasattr(self, "cp_ip_edit"): self.cp_ip_edit.setText(f"{s.bind_ip}:{s.port}")
            self._rerender_console()
            self._refresh_installed_addons()
            props_file = s.server_dir / "server.properties"
            self.props_editor.setPlainText(props_file.read_text(encoding="utf-8") if props_file.exists() else "")

    def _create_server_action(self):
        name = self.wiz_name.text().strip() or "Nexus Server"
        slug = f"srv-{len(self.servers) + 1}-{os.urandom(2).hex()}"
        cfg = ServerConfig(
            id=slug,
            name=name,
            motd=self.wiz_motd.text().strip(),
            mc_version=self.wiz_version.currentText().strip(),
            software=self.wiz_software.currentText(),
            ram_mb=self.wiz_ram.value(),
            bind_ip=self.wiz_bind_ip.text().strip() or "0.0.0.0",
            port=self.wiz_port.value(),
            max_players=self.wiz_max_players.value(),
            gamemode=self.wiz_gamemode.currentText(),
            difficulty=self.wiz_difficulty.currentText(),
            level_type=self.wiz_world_type.currentText(),
            level_seed=self.wiz_seed.text().strip(),
            view_distance=self.wiz_view.value(),
            simulation_distance=self.wiz_sim.value(),
            pvp=self.wiz_pvp.isChecked(),
            online_mode=self.wiz_online.isChecked(),
            white_list=self.wiz_whitelist.isChecked(),
        )
        self.btn_create_srv.setEnabled(False)
        self.tabs.setCurrentIndex(1)
        self.log_buffers[cfg.id] = []

        self.prov_worker = ProvisionWorker(cfg)
        self.prov_worker.log_msg.connect(lambda m, sid=cfg.id: self._append_log(sid, m))
        self.prov_worker.done.connect(lambda ok, msg: self._on_provision_done(ok, msg))
        self.prov_worker.start()

    def _on_provision_done(self, ok: bool, msg: str):
        self.btn_create_srv.setEnabled(True)
        self.reload_servers(len(self.servers))
        if not ok:
            QMessageBox.warning(self, "Server Creation Error", msg)

    def _append_log(self, server_id: str, line: str):
        stamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{stamp}] {line}"
        buf = self.log_buffers.setdefault(server_id, [])
        buf.append(formatted)
        if len(buf) > 1500:
            del buf[:300]
        cur = self.current_server()
        if cur and cur.id == server_id:
            flt = self.log_search.text().strip().lower()
            if not flt or flt in formatted.lower():
                self._insert_colored_line(formatted)

    def _insert_colored_line(self, line: str):
        low = line.lower()
        if "error" in low or "exception" in low or "failed" in low:
            color = "#ff5555"
        elif "warn" in low:
            color = "#ffbe0b"
        elif "done (" in low or "ready!" in low:
            color = "#4ade80"
        else:
            color = "#e2e8f0"
        self.srv_console.append(f'<span style="color:{color};">{line}</span>')
        self.srv_console.moveCursor(QTextCursor.End)

    def _rerender_console(self):
        self.srv_console.clear()
        s = self.current_server()
        if not s:
            return
        flt = self.log_search.text().strip().lower()
        for line in self.log_buffers.get(s.id, []):
            if not flt or flt in line.lower():
                self._insert_colored_line(line)

    def _clear_current_logs(self):
        s = self.current_server()
        if s:
            self.log_buffers[s.id] = []
            self.srv_console.clear()

    def _start_current_server(self):
        s = self.current_server()
        if not s:
            return
        if s.id in self.workers and self.workers[s.id].isRunning():
            return
        # Free any orphaned server.jar on the same port if no worker owns it
        if not any(w.isRunning() for w in self.workers.values()):
            subprocess.run(["pkill", "-9", "-f", "server.jar"], stderr=subprocess.DEVNULL)
        w = ServerProcessWorker(s)
        w.log_line.connect(lambda line, sid=s.id: self._append_log(sid, line))
        w.stopped.connect(lambda code, sid=s.id: self._on_server_stopped(sid, code))
        self.workers[s.id] = w
        w.start()
        self.reload_servers(self.srv_list.currentRow())

    def _stop_current_server(self):
        s = self.current_server()
        if s and s.id in self.workers and self.workers[s.id].isRunning():
            self._append_log(s.id, "[NEXUS-STUDIO] Sending graceful 'stop' command...")
            self.workers[s.id].send_command("stop")

    def _restart_current_server(self):
        s = self.current_server()
        if not s:
            return
        if s.id in self.workers and self.workers[s.id].isRunning():
            self.pending_restart = s.id
            self._stop_current_server()
        else:
            self._start_current_server()

    def _kill_current_server(self):
        s = self.current_server()
        if s and s.id in self.workers and self.workers[s.id].isRunning():
            self.workers[s.id].kill_hard()
            self._append_log(s.id, "[NEXUS-STUDIO] Process terminated forcefully.")

    def _on_server_stopped(self, server_id: str, code: int):
        self._append_log(server_id, f"[NEXUS-STUDIO] Server stopped (exit code {code}).")
        self.reload_servers(self.srv_list.currentRow())
        if self.pending_restart == server_id:
            self.pending_restart = None
            self._start_current_server()

    def _send_console_command(self, cmd: str):
        s = self.current_server()
        if not s:
            return
        self._append_log(s.id, f"> {cmd}")
        if s.id in self.workers and self.workers[s.id].isRunning():
            self.workers[s.id].send_command(cmd)
        else:
            self._append_log(s.id, "[WARN] Server is offline. Start the server first to execute commands.")

    def _poll_server_metrics(self):
        s = self.current_server()
        if not s:
            return
        disk_mb = get_folder_size_mb(s.server_dir)
        w = self.workers.get(s.id)
        if w and w.isRunning() and w.proc and w.proc.poll() is None:
            self.lbl_srv_status.setText(f"STATUS: 🟢 ONLINE (PID {w.proc.pid})")
            uptime_sec = int(time.time() - w.start_ts)
            h, rem = divmod(uptime_sec, 3600)
            m, sec = divmod(rem, 60)
            try:
                p = psutil.Process(w.proc.pid)
                cpu = round(p.cpu_percent(interval=None), 1)
                ram_mb = round(p.memory_info().rss / (1024 * 1024), 1)
                self.lbl_srv_cpu_ram.setText(f"CPU: {cpu}% | RAM: {ram_mb}/{s.ram_mb} MB")
            except Exception:
                pass
            self.lbl_srv_disk_up.setText(f"Disk: {disk_mb} MB | Uptime: {h:02d}:{m:02d}:{sec:02d}")
        else:
            self.lbl_srv_status.setText("STATUS: ⚫ OFFLINE")
            self.lbl_srv_cpu_ram.setText(f"CPU: 0% | RAM: 0/{s.ram_mb} MB")
            self.lbl_srv_disk_up.setText(f"Disk: {disk_mb} MB | Uptime: 00:00:00")

    def _backup_current_server(self):
        s = self.current_server()
        if not s:
            return
        arc = create_server_backup(s)
        self._append_log(s.id, f"[BACKUP] Created archive: {arc}")
        QMessageBox.information(self, "Backup Created", f"Saved server backup to:\n{arc}")

    def _open_current_server_folder(self):
        s = self.current_server()
        if s and s.server_dir.exists():
            subprocess.Popen(["xdg-open", str(s.server_dir)])


    def _cleanup_empty_servers(self):
        removed = 0
        for s in list(self.servers):
            if not (s.server_dir / "server.jar").exists():
                delete_server(s)
                removed += 1
        self.reload_servers(0)
        QMessageBox.information(self, "Cleanup Complete", f"Removed {removed} unprovisioned server entries.")

    def _install_essential_plugin_pack(self):
        s = self.current_server()
        if not s:
            return
        pack = ["essentialsx", "luckperms", "viaversion", "worldedit"] if s.software.lower() in ("paper", "purpur") else ["lithium", "ferrite-core", "krypton"]
        self._append_log(s.id, f"[NEXUS-PACK] Installing {len(pack)} core server addons...")
        for slug in pack:
            try:
                fn = install_server_addon(slug, s)
                self._append_log(s.id, f"  Installed {fn}")
            except Exception as exc:
                self._append_log(s.id, f"  Skipped {slug}: {exc}")
        self._refresh_installed_addons()

    def _launch_public_tunnel(self):
        s = self.current_server()
        if not s:
            return
        if shutil.which("playit"):
            subprocess.Popen(["konsole", "-e", "playit"])
            self._append_log(s.id, "[TUNNEL] Launched Playit.gg tunnel in Konsole!")
        else:
            self._append_log(s.id, f"[TUNNEL] Starting instant public TCP tunnel for port {s.port} via ssh.localhost.run / bore...")
            subprocess.Popen(["konsole", "-e", "bash", "-c", f"echo 'Share the forwarding address below with your friends:'; ssh -o StrictHostKeyChecking=no -R 0:localhost:{s.port} nokey@localhost.run; read"])


    def _apply_server_ip_change(self):
        s = self.current_server()
        if not s:
            return
        raw = self.cp_ip_edit.text().strip()
        host, _, p_str = raw.partition(":")
        s.bind_ip = host.strip() or "0.0.0.0"
        if p_str.strip().isdigit():
            s.port = int(p_str.strip())
        save_server_meta(s)
        write_server_properties(s)
        self.lbl_srv_meta.setText(f"{s.software} {s.mc_version} | {s.bind_ip}:{s.port}")
        self._append_log(s.id, f"[CONFIG] Updated server-ip={s.bind_ip} and server-port={s.port} in server.properties!")

    def _delete_current_server(self):
        s = self.current_server()
        if not s:
            return
        if s.id in self.workers and self.workers[s.id].isRunning():
            QMessageBox.warning(self, "Server Running", "Stop the server before deleting it.")
            return
        if QMessageBox.question(self, "Delete Server", f"Permanently delete '{s.name}' and its worlds?") == QMessageBox.Yes:
            delete_server(s)
            self.reload_servers(0)

    def _emit_join_server(self):
        s = self.current_server()
        if s:
            self.join_local_server.emit(f"127.0.0.1:{s.port}", s.mc_version)

    def _search_addons(self):
        s = self.current_server()
        if not s:
            return
        q = self.addon_query.text().strip()
        try:
            hits = search_server_addons(q, s.software, s.mc_version)
            self.addon_table.setRowCount(len(hits))
            for r, h in enumerate(hits):
                self.addon_table.setItem(r, 0, QTableWidgetItem(h.get("title", "")))
                self.addon_table.setItem(r, 1, QTableWidgetItem(f"{h.get('downloads', 0):,}"))
                self.addon_table.setItem(r, 2, QTableWidgetItem(h.get("slug", "")))
        except Exception as exc:
            QMessageBox.warning(self, "Addon Search Error", str(exc))

    def _install_selected_addon(self):
        s = self.current_server()
        row = self.addon_table.currentRow()
        if not s or row < 0:
            return
        slug = self.addon_table.item(row, 2).text()
        try:
            fn = install_server_addon(slug, s)
            self._append_log(s.id, f"[ADDON] Installed {fn}")
            self._refresh_installed_addons()
        except Exception as exc:
            QMessageBox.warning(self, "Addon Install Error", str(exc))

    def _refresh_installed_addons(self):
        self.installed_addons_list.clear()
        s = self.current_server()
        if not s:
            return
        sub = "plugins" if s.software.lower() in ("paper", "purpur") else "mods"
        folder = s.server_dir / sub
        if folder.exists():
            for f in sorted(folder.iterdir()):
                if f.is_file():
                    self.installed_addons_list.addItem(f"[{sub}] {f.name}")

    def _toggle_server_addon(self):
        s = self.current_server()
        item = self.installed_addons_list.currentItem()
        if not s or not item:
            return
        sub = item.text().split("]")[0].lstrip("[")
        fname = item.text().split("] ", 1)[1]
        fpath = s.server_dir / sub / fname
        if fpath.exists():
            fpath.rename(fpath.with_name(fname[:-9] if fname.endswith(".disabled") else fname + ".disabled"))
            self._refresh_installed_addons()

    def _delete_server_addon(self):
        s = self.current_server()
        item = self.installed_addons_list.currentItem()
        if not s or not item:
            return
        sub = item.text().split("]")[0].lstrip("[")
        fname = item.text().split("] ", 1)[1]
        fpath = s.server_dir / sub / fname
        if fpath.exists():
            fpath.unlink()
            self._refresh_installed_addons()

    def _run_player_action(self, template: str):
        user = self.player_target_edit.text().strip()
        if not user:
            QMessageBox.information(self, "Player Required", "Enter a player username first.")
            return
        self._send_console_command(template.format(user=user))

    def _save_raw_properties(self):
        s = self.current_server()
        if s:
            (s.server_dir / "server.properties").write_text(self.props_editor.toPlainText(), encoding="utf-8")
            self._append_log(s.id, "[CONFIG] Saved server.properties (restart server to apply changes).")
