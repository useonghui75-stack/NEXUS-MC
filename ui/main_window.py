import os
import re
import subprocess
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import InstanceProfile, delete_profile, load_profiles, save_profile
from core.java_manager import detect_java_installations
from core.mojang import fetch_version_list
from core.runner import launch_instance


class LaunchWorker(QThread):
    log_line = pyqtSignal(str)
    finished_code = pyqtSignal(int)

    def __init__(self, profile: InstanceProfile, username: str):
        super().__init__()
        self.profile = profile
        self.username = username

    def run(self):
        try:
            proc = launch_instance(self.profile, self.username, self.log_line.emit)
            assert proc.stdout is not None
            for line in proc.stdout:
                self.log_line.emit(line.rstrip())
            code = proc.wait()
            self.finished_code.emit(code)
        except Exception as exc:
            self.log_line.emit(f"[ERROR] {exc}")
            self.finished_code.emit(-1)


class LauncherWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Custom MC Launcher (Cracked • Multi-Server • Fabric • Multi-Java)")
        self.resize(980, 620)
        self.profiles: list[InstanceProfile] = []
        self.worker: LaunchWorker | None = None

        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)

        # Left sidebar: Profiles
        left_box = QVBoxLayout()
        left_box.addWidget(QLabel("<b>Server / Horizon Instances</b>"))
        self.profile_list = QListWidget()
        self.profile_list.currentRowChanged.connect(self.on_select_profile)
        left_box.addWidget(self.profile_list)

        btn_row = QHBoxLayout()
        self.btn_new = QPushButton("+ New Profile")
        self.btn_new.clicked.connect(self.create_profile)
        self.btn_del = QPushButton("Delete")
        self.btn_del.clicked.connect(self.remove_profile)
        btn_row.addWidget(self.btn_new)
        btn_row.addWidget(self.btn_del)
        left_box.addLayout(btn_row)
        main_layout.addLayout(left_box, 1)

        # Right panel: Config + Play + Console
        right_box = QVBoxLayout()
        form = QFormLayout()

        self.username_edit = QLineEdit("Player")
        form.addRow("Offline Username:", self.username_edit)

        self.name_edit = QLineEdit()
        form.addRow("Profile Name:", self.name_edit)

        self.version_combo = QComboBox()
        self.version_combo.setEditable(True)
        self.version_combo.addItems(["1.21.11", "1.21.4", "1.21.1", "1.20.4", "1.20.1", "1.18.2", "1.16.5", "1.12.2", "1.8.9"])
        form.addRow("MC / Horizon Version:", self.version_combo)

        self.loader_combo = QComboBox()
        self.loader_combo.addItems(["fabric", "vanilla"])
        form.addRow("Mod Loader:", self.loader_combo)

        self.fabric_ver_edit = QLineEdit()
        self.fabric_ver_edit.setPlaceholderText("Leave blank for latest stable Fabric")
        form.addRow("Fabric Loader Ver:", self.fabric_ver_edit)

        self.java_combo = QComboBox()
        self.java_combo.setEditable(True)
        self.refresh_java_list()
        form.addRow("Java Runtime:", self.java_combo)

        ram_row = QHBoxLayout()
        self.min_ram_spin = QSpinBox()
        self.min_ram_spin.setRange(512, 16384)
        self.min_ram_spin.setSingleStep(512)
        self.max_ram_spin = QSpinBox()
        self.max_ram_spin.setRange(1024, 16384)
        self.max_ram_spin.setSingleStep(512)
        ram_row.addWidget(QLabel("Min MB:"))
        ram_row.addWidget(self.min_ram_spin)
        ram_row.addWidget(QLabel("Max MB:"))
        ram_row.addWidget(self.max_ram_spin)
        form.addRow("Memory Allocation:", ram_row)

        self.server_edit = QLineEdit()
        self.server_edit.setPlaceholderText("Optional auto-join IP (e.g. play.myserver.net:25565)")
        form.addRow("Server Address:", self.server_edit)

        self.jvm_args_edit = QLineEdit()
        form.addRow("JVM Flags:", self.jvm_args_edit)

        right_box.addLayout(form)

        action_row = QHBoxLayout()
        self.btn_save = QPushButton("Save Profile")
        self.btn_save.clicked.connect(self.save_current_profile)
        self.btn_mods = QPushButton("Open Mods Folder")
        self.btn_mods.clicked.connect(self.open_mods_folder)
        self.btn_fetch_vers = QPushButton("Fetch All Mojang Versions")
        self.btn_fetch_vers.clicked.connect(self.load_all_versions)
        self.btn_play = QPushButton("▶ LAUNCH GAME")
        self.btn_play.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold; padding: 8px;")
        self.btn_play.clicked.connect(self.start_game)

        action_row.addWidget(self.btn_save)
        action_row.addWidget(self.btn_mods)
        action_row.addWidget(self.btn_fetch_vers)
        action_row.addWidget(self.btn_play, 1)
        right_box.addLayout(action_row)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFont(QFont("Monospace", 9))
        right_box.addWidget(self.console, 1)

        main_layout.addLayout(right_box, 2)
        self.reload_profiles()

    def refresh_java_list(self):
        self.java_combo.clear()
        self.java_combo.addItem("auto")
        for major, path in sorted(detect_java_installations().items()):
            self.java_combo.addItem(f"Java {major} ({path})", path)

    def reload_profiles(self, select_idx: int = 0):
        self.profiles = load_profiles()
        self.profile_list.clear()
        for p in self.profiles:
            self.profile_list.addItem(f"{p.name} [{p.mc_version} • {p.loader}]")
        if self.profiles:
            self.profile_list.setCurrentRow(min(select_idx, len(self.profiles) - 1))

    def on_select_profile(self, row: int):
        if row < 0 or row >= len(self.profiles):
            return
        p = self.profiles[row]
        self.name_edit.setText(p.name)
        self.version_combo.setCurrentText(p.mc_version)
        self.loader_combo.setCurrentText(p.loader)
        self.fabric_ver_edit.setText(p.fabric_version)
        self.java_combo.setCurrentText(p.java_path)
        self.min_ram_spin.setValue(p.min_ram_mb)
        self.max_ram_spin.setValue(p.max_ram_mb)
        self.server_edit.setText(p.server_address)
        self.jvm_args_edit.setText(p.jvm_args)

    def current_profile(self) -> InstanceProfile | None:
        row = self.profile_list.currentRow()
        if 0 <= row < len(self.profiles):
            return self.profiles[row]
        return None

    def save_current_profile(self):
        p = self.current_profile()
        if not p:
            return
        java_val = self.java_combo.currentData() or self.java_combo.currentText().strip()
        p.name = self.name_edit.text().strip() or p.name
        p.mc_version = self.version_combo.currentText().strip()
        p.loader = self.loader_combo.currentText()
        p.fabric_version = self.fabric_ver_edit.text().strip()
        p.java_path = java_val
        p.min_ram_mb = self.min_ram_spin.value()
        p.max_ram_spin_val = self.max_ram_spin.value()
        p.max_ram_mb = self.max_ram_spin.value()
        p.server_address = self.server_edit.text().strip()
        p.jvm_args = self.jvm_args_edit.text().strip()
        save_profile(p)
        self.reload_profiles(self.profile_list.currentRow())
        self.console.append(f"[INFO] Saved profile '{p.name}'")

    def create_profile(self):
        slug = f"server-{len(self.profiles) + 1}-{os.urandom(2).hex()}"
        new_p = InstanceProfile(
            id=slug,
            name=f"Server Profile #{len(self.profiles) + 1}",
            mc_version="1.21.11",
            loader="fabric",
        )
        save_profile(new_p)
        self.reload_profiles(len(self.profiles))

    def remove_profile(self):
        p = self.current_profile()
        if not p or len(self.profiles) <= 1:
            return
        delete_profile(p.id)
        self.reload_profiles(0)

    def open_mods_folder(self):
        p = self.current_profile()
        if not p:
            return
        mods_dir = p.game_dir / "mods"
        mods_dir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(mods_dir)])

    def load_all_versions(self):
        try:
            vers = fetch_version_list(releases_only=True)
            cur = self.version_combo.currentText()
            self.version_combo.clear()
            self.version_combo.addItems(vers)
            self.version_combo.setCurrentText(cur)
            self.console.append(f"[INFO] Loaded {len(vers)} Minecraft releases.")
        except Exception as exc:
            QMessageBox.warning(self, "Fetch Error", str(exc))

    def start_game(self):
        if self.worker and self.worker.isRunning():
            return
        self.save_current_profile()
        p = self.current_profile()
        if not p:
            return
        self.console.clear()
        self.btn_play.setEnabled(False)
        self.worker = LaunchWorker(p, self.username_edit.text())
        self.worker.log_line.connect(self.console.append)
        self.worker.finished_code.connect(self.on_game_exit)
        self.worker.start()

    def on_game_exit(self, code: int):
        self.btn_play.setEnabled(True)
        self.console.append(f"[INFO] Minecraft exited with code {code}.")
