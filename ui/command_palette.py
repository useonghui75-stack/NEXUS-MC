"""NEXUS MC v5.0 — Ctrl+K Global Command Palette."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QDialog, QLabel, QLineEdit, QListWidget, QVBoxLayout

class CommandPaletteDialog(QDialog):
    action_triggered = pyqtSignal(str)

    COMMANDS = [
        ("Action: Launch Active Minecraft Instance", "launch_game"),
        ("Action: Install Ultra FPS Mod Stack (Sodium + Lithium)", "install_fps_stack"),
        ("Page: Home Command Dashboard", "page:0"),
        ("Page: Installations & Version Manager", "page:1"),
        ("Page: Modrinth Mods Library", "page:2"),
        ("Page: Shaders & Resource Packs Studio", "page:3"),
        ("Page: Multiplayer Server Browser", "page:4"),
        ("Page: NEXUS Server Studio (Create & Host Server)", "page:5"),
        ("Page: Performance Lab & Telemetry", "page:6"),
        ("Page: Backups, Files & Crash Reports", "page:7"),
        ("Page: Accounts & Skin Studio", "page:8"),
        ("Page: Customization, Themes & Developer Tools", "page:9"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("NEXUS Command Palette")
        self.setModal(True)
        self.resize(540, 340)
        self.setStyleSheet("QDialog { background-color: #0b0d14; border: 2px solid #7c3aed; border-radius: 10px; }")

        vl = QVBoxLayout(self)
        hdr = QLabel("<b>NEXUS COMMAND PALETTE</b>  <span style='color:#64748b;'>(Type to filter, Enter to execute)</span>")
        vl.addWidget(hdr)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Search pages, server studio, backups, or actions...")
        self.inp.textChanged.connect(self._filter)
        self.inp.returnPressed.connect(self._exec_current)
        vl.addWidget(self.inp)

        self.lst = QListWidget()
        self.lst.itemActivated.connect(lambda _: self._exec_current())
        vl.addWidget(self.lst)
        self._filter("")

    def _filter(self, text: str):
        q = text.strip().lower()
        self.lst.clear()
        self.filtered = [(lbl, code) for lbl, code in self.COMMANDS if q in lbl.lower()]
        for lbl, _ in self.filtered:
            self.lst.addItem(lbl)
        if self.filtered:
            self.lst.setCurrentRow(0)

    def _exec_current(self):
        row = self.lst.currentRow()
        if 0 <= row < len(self.filtered):
            _, code = self.filtered[row]
            self.accept()
            self.action_triggered.emit(code)
