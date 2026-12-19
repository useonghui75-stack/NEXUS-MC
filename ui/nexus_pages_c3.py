"""NEXUS MC v7.0 — Rich Modrinth Browser (Auto-Loaded Popular Mods, Sorting, Inspector & .mrpack Importer)."""
import os
import subprocess
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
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
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import InstanceProfile, delete_profile, save_profile
from core.modrinth import import_mrpack_archive, install_project_latest, search_projects
from core.mojang import fetch_version_list
from core.nexus_icons import make_vector_icon

class InstancesPage(QWidget):
    profiles_changed = pyqtSignal()

    def __init__(self, get_profiles_fn, get_active_idx_fn, set_active_idx_fn):
        super().__init__()
        self.get_profiles = get_profiles_fn
        self.get_active_idx = get_active_idx_fn
        self.set_active_idx = set_active_idx_fn
        self._build_ui()

    def _build_ui(self):
        hl = QHBoxLayout(self)
        hl.setContentsMargins(20, 18, 20, 18)
        hl.setSpacing(14)

        left = QFrame()
        left.setObjectName("GlassCard")
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>ALL INSTANCES</b>"))

        self.inst_list = QListWidget()
        self.inst_list.currentRowChanged.connect(self._on_row)
        ll.addWidget(self.inst_list)

        b_row = QHBoxLayout()
        b_new = QPushButton("New Instance")
        b_new.setObjectName("CardLaunchBtn")
        b_new.clicked.connect(self._create_inst)
        b_mrpack = QPushButton("Import .mrpack")
        b_mrpack.clicked.connect(self._import_mrpack)
        b_del = QPushButton("Delete")
        b_del.clicked.connect(self._delete_inst)
        b_row.addWidget(b_new)
        b_row.addWidget(b_mrpack)
        b_row.addWidget(b_del)
        ll.addLayout(b_row)
        hl.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("GlassCard")
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("<b>INSTANCE & RESOLUTION SETTINGS</b>"))
        form = QFormLayout()

        self.name_edit = QLineEdit()
        form.addRow("Profile Name:", self.name_edit)

        self.ver_combo = QComboBox()
        self.ver_combo.setEditable(True)
        self.ver_combo.addItems(["1.21.11", "1.21.4", "1.21.1", "1.20.4", "1.20.1", "1.18.2", "1.16.5", "1.12.2", "1.8.9"])
        form.addRow("Minecraft Version:", self.ver_combo)

        self.loader_combo = QComboBox()
        self.loader_combo.addItems(["fabric", "vanilla"])
        form.addRow("Mod Loader:", self.loader_combo)

        self.srv_edit = QLineEdit()
        self.srv_edit.setPlaceholderText("Optional auto-connect IP (e.g. horizon:custom or 127.0.0.1:25565)")
        form.addRow("Direct Server IP:", self.srv_edit)

        self.jvm_edit = QLineEdit()
        form.addRow("JVM Arguments:", self.jvm_edit)
        rl.addLayout(form)

        act = QHBoxLayout()
        b_save = QPushButton("Save Changes")
        b_save.setObjectName("CardLaunchBtn")
        b_save.clicked.connect(self._save_inst)
        b_dir = QPushButton("Open Instance Folder")
        b_dir.clicked.connect(self._open_dir)
        b_vers = QPushButton("Fetch All Mojang Releases")
        b_vers.clicked.connect(self._fetch_versions)
        act.addWidget(b_save)
        act.addWidget(b_dir)
        act.addWidget(b_vers)
        rl.addLayout(act)
        rl.addStretch()
        hl.addWidget(right, 2)

    def sync_view(self):
        profs = self.get_profiles()
        idx = self.get_active_idx()
        self.inst_list.blockSignals(True)
        self.inst_list.clear()
        for p in profs:
            self.inst_list.addItem(f"{p.name}  [{p.mc_version} • {p.loader}]")
        if 0 <= idx < len(profs):
            self.inst_list.setCurrentRow(idx)
            p = profs[idx]
            self.name_edit.setText(p.name)
            self.ver_combo.setCurrentText(p.mc_version)
            self.loader_combo.setCurrentText(p.loader)
            self.srv_edit.setText(p.server_address)
            self.jvm_edit.setText(p.jvm_args)
        self.inst_list.blockSignals(False)

    def _on_row(self, row: int):
        profs = self.get_profiles()
        if 0 <= row < len(profs):
            self.set_active_idx(row)
            self.profiles_changed.emit()

    def _save_inst(self):
        profs = self.get_profiles()
        idx = self.get_active_idx()
        if 0 <= idx < len(profs):
            p = profs[idx]
            p.name = self.name_edit.text().strip() or p.name
            p.mc_version = self.ver_combo.currentText().strip()
            p.loader = self.loader_combo.currentText()
            p.server_address = self.srv_edit.text().strip()
            p.jvm_args = self.jvm_edit.text().strip()
            save_profile(p)
            self.profiles_changed.emit()

    def _create_inst(self):
        profs = self.get_profiles()
        slug = f"nexus-{len(profs) + 1}-{os.urandom(2).hex()}"
        new_p = InstanceProfile(id=slug, name=f"Horizon Instance #{len(profs) + 1}", mc_version="1.21.11", loader="fabric")
        save_profile(new_p)
        self.set_active_idx(len(profs))
        self.profiles_changed.emit()

    def _import_mrpack(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Modrinth Modpack (.mrpack)", str(Path.home()), "Modrinth Modpack (*.mrpack)")
        if not path:
            return
        profs = self.get_profiles()
        slug = f"mrpack-{len(profs) + 1}-{os.urandom(2).hex()}"
        new_p = InstanceProfile(id=slug, name=Path(path).stem, mc_version="1.21.11", loader="fabric")
        try:
            pack_name, mc_ver = import_mrpack_archive(Path(path), new_p.game_dir)
            new_p.name = pack_name
            new_p.mc_version = mc_ver
            save_profile(new_p)
            self.set_active_idx(len(profs))
            self.profiles_changed.emit()
            QMessageBox.information(self, "Modpack Imported", f"Installed '{pack_name}' ({mc_ver}) cleanly!")
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))

    def _delete_inst(self):
        profs = self.get_profiles()
        idx = self.get_active_idx()
        if len(profs) > 1 and 0 <= idx < len(profs):
            delete_profile(profs[idx].id)
            self.set_active_idx(0)
            self.profiles_changed.emit()

    def _open_dir(self):
        profs = self.get_profiles()
        idx = self.get_active_idx()
        if 0 <= idx < len(profs):
            d = profs[idx].game_dir
            d.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["xdg-open", str(d)])

    def _fetch_versions(self):
        try:
            vers = fetch_version_list(releases_only=True)
            cur = self.ver_combo.currentText()
            self.ver_combo.clear()
            self.ver_combo.addItems(vers)
            self.ver_combo.setCurrentText(cur)
        except Exception as exc:
            QMessageBox.warning(self, "Manifest Error", str(exc))

class ContentBrowserPage(QWidget):
    """Rich Modrinth Manager with Popular Auto-Load, Sorting, Description Preview & Local Toggle."""
    content_changed = pyqtSignal()

    def __init__(self, project_type: str, folder_name: str, title: str, icon_kind: str, get_active_profile_fn):
        super().__init__()
        self.project_type = project_type
        self.folder_name = folder_name
        self.title = title
        self.icon_kind = icon_kind
        self.get_active_profile = get_active_profile_fn
        self.current_hits: list[dict] = []
        self._initial_loaded = False
        self._build_ui()

    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(20, 18, 20, 18)
        vl.setSpacing(12)

        top = QFrame()
        top.setObjectName("GlassCard")
        tl = QHBoxLayout(top)
        tl.addWidget(QLabel(f"<b>{self.title}</b>"))

        if self.project_type != "mod":
            self.sub_type = QComboBox()
            self.sub_type.addItems(["shader", "resourcepack"])
            self.sub_type.currentTextChanged.connect(self._on_sub_changed)
            tl.addWidget(self.sub_type)

        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["downloads", "relevance", "newest", "updated"])
        self.sort_combo.currentTextChanged.connect(self.run_search)
        tl.addWidget(QLabel("Sort:"))
        tl.addWidget(self.sort_combo)

        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Search Modrinth (leave empty for top most-downloaded)...")
        self.query_edit.returnPressed.connect(self.run_search)
        tl.addWidget(self.query_edit, 1)

        b_search = QPushButton("Search")
        b_search.setObjectName("CardLaunchBtn")
        b_search.clicked.connect(self.run_search)
        tl.addWidget(b_search)
        vl.addWidget(top)

        split = QHBoxLayout()
        left = QFrame()
        left.setObjectName("GlassCard")
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>MODRINTH CATALOG (CLICK ROW FOR DETAILS)</b>"))

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Project Name", "Author", "Downloads", "Slug"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.currentCellChanged.connect(self._on_select_hit)
        ll.addWidget(self.table, 2)

        self.desc_preview = QTextEdit()
        self.desc_preview.setReadOnly(True)
        self.desc_preview.setMaximumHeight(85)
        self.desc_preview.setPlaceholderText("Select a mod/shader above to inspect its description and author...")
        ll.addWidget(self.desc_preview)

        b_inst = QPushButton("Install Selected to Active Instance")
        b_inst.setObjectName("CardLaunchBtn")
        b_inst.clicked.connect(self._install_selected)
        ll.addWidget(b_inst)
        split.addWidget(left, 3)

        right = QFrame()
        right.setObjectName("GlassCard")
        rl = QVBoxLayout(right)
        rl.addWidget(QLabel("<b>INSTALLED INSTANCE FILES</b>"))
        self.local_list = QListWidget()
        rl.addWidget(self.local_list)

        r_row = QHBoxLayout()
        b_tog = QPushButton("Enable / Disable")
        b_tog.clicked.connect(self._toggle_local)
        b_del = QPushButton("Delete File")
        b_del.clicked.connect(self._delete_local)
        b_folder = QPushButton("Folder")
        b_folder.clicked.connect(self._open_folder)
        r_row.addWidget(b_tog)
        r_row.addWidget(b_del)
        r_row.addWidget(b_folder)
        rl.addLayout(r_row)
        split.addWidget(right, 2)

        vl.addLayout(split, 1)

    def _on_sub_changed(self, txt: str):
        self.project_type = txt
        self.folder_name = "shaderpacks" if txt == "shader" else "resourcepacks"
        self.refresh_local()
        self.run_search()

    def run_search(self):
        p = self.get_active_profile()
        if not p:
            return
        try:
            hits = search_projects(
                self.query_edit.text().strip(),
                project_type=self.project_type,
                mc_version=p.mc_version,
                loader=p.loader,
                index=self.sort_combo.currentText(),
            )
            self.current_hits = hits
            self.table.setRowCount(len(hits))
            for r, h in enumerate(hits):
                self.table.setItem(r, 0, QTableWidgetItem(h.get("title", "")))
                self.table.setItem(r, 1, QTableWidgetItem(h.get("author", "")))
                self.table.setItem(r, 2, QTableWidgetItem(f"{h.get('downloads', 0):,}"))
                self.table.setItem(r, 3, QTableWidgetItem(h.get("slug", "")))
            if hits:
                self.table.selectRow(0)
        except Exception as exc:
            QMessageBox.warning(self, "Modrinth Search Error", str(exc))

    def _on_select_hit(self, row: int, _col: int, _prev_r: int, _prev_c: int):
        if 0 <= row < len(self.current_hits):
            h = self.current_hits[row]
            self.desc_preview.setPlainText(
                f"{h.get('title')} by {h.get('author')}  •  {h.get('downloads', 0):,} downloads\n"
                f"{h.get('description', '')}"
            )

    def _install_selected(self):
        p = self.get_active_profile()
        row = self.table.currentRow()
        if not p or row < 0:
            return
        slug = self.table.item(row, 3).text()
        target = p.game_dir / self.folder_name
        try:
            if self.project_type == "mod" and slug != "fabric-api":
                # Ensure fabric-api is always present for Fabric mods
                if p.loader == "fabric" and not list(target.glob("fabric-api*.jar")):
                    install_project_latest("fabric-api", target, mc_version=p.mc_version, loader="fabric")
            fn = install_project_latest(slug, target, mc_version=p.mc_version, loader=p.loader if self.project_type == "mod" else "")
            self.refresh_local()
            self.content_changed.emit()
            QMessageBox.information(self, "Installed", f"Installed {fn}!")
        except Exception as exc:
            QMessageBox.warning(self, "Install Error", str(exc))

    def refresh_local(self):
        self.local_list.clear()
        p = self.get_active_profile()
        if not p:
            return
        d = p.game_dir / self.folder_name
        if d.exists():
            for f in sorted(d.iterdir()):
                if f.is_file():
                    self.local_list.addItem(f.name)
        if not self._initial_loaded:
            self._initial_loaded = True
            self.run_search()

    def _toggle_local(self):
        p = self.get_active_profile()
        item = self.local_list.currentItem()
        if not p or not item:
            return
        fn = item.text()
        fp = p.game_dir / self.folder_name / fn
        if fp.exists():
            fp.rename(fp.with_name(fn[:-9] if fn.endswith(".disabled") else fn + ".disabled"))
            self.refresh_local()
            self.content_changed.emit()

    def _delete_local(self):
        p = self.get_active_profile()
        item = self.local_list.currentItem()
        if not p or not item:
            return
        fp = p.game_dir / self.folder_name / item.text()
        if fp.exists():
            fp.unlink()
            self.refresh_local()
            self.content_changed.emit()

    def _open_folder(self):
        p = self.get_active_profile()
        if p:
            d = p.game_dir / self.folder_name
            d.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["xdg-open", str(d)])
