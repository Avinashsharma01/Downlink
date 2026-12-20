import json
import shutil
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QInputDialog,
    QListWidget,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QWidget,
)

from .catalog import INDEX, OPTIONS, VERSION
from .editor import text_dialog
from .home import Home, insert, table
from .library import Library
from .model import Job
from .queue import Queue
from .storage import Store
from .style import INK, MINT, SOFT, box, button, confirm, field, glyph, label, row, vector
from .watchlist import Watchlist

GUIDE_URL = "https://github.com/Avinashsharma01/Downlink/blob/main/docs/usage.md"


class Window(Queue, QWidget):
    def __init__(self, path=None):
        super().__init__()
        self.setWindowTitle("Downlink 0.2.0  ·  yt-dlp")
        self.setObjectName("canvas")
        self.resize(1120, 810)
        self.setMinimumSize(870, 570)
        self.store = Store(
            path
            or Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "library.sqlite"
        )
        self.pending = []
        self.paused = False
        self.closing = False
        self.sessions = {}
        self.logs = {}
        self.files = {}
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sidebar, nav = box(margin=(15, 28, 15, 22), gap=6, role="sidebar")
        sidebar.setFixedWidth(218)
        root.addWidget(sidebar)
        brand, bl = box(True, (12, 0, 0, 0), 11)
        bl.addWidget(glyph("logo", size=35))
        bl.addWidget(label("Downlink", "brand"))
        bl.addStretch()
        nav.addWidget(brand)
        nav.addSpacing(26)
        self.nav = QButtonGroup(self)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        self.home = Home(self)
        self.library = Library(self)
        self.watchlist = Watchlist(self)
        for i, (name, icon, page) in enumerate(
            [
                ("New download", "new", self.home),
                ("Queue", "queue", self.queue_page()),
                ("History", "history", self.history_page()),
                ("Profiles", "profile", self.profiles_page()),
                ("Engine && tools", "engine", self.tools_page()),
                ("Media library", "video", self.library),
                ("Watchlist", "watch", self.watchlist),
            ]
        ):
            if i in (0, 3):
                if i:
                    nav.addSpacing(22)
                nav.addWidget(label("    " + ("WORKSPACE" if i == 0 else "LIBRARY"), "eyebrow"))
                nav.addSpacing(5)
            b = button("  " + name, lambda _, idx=i: self.show_page(idx), icon, "nav")
            b.setProperty("glyph", icon)
            b.setCheckable(True)
            self.nav.addButton(b, i)
            nav.addWidget(b)
            wrap, content = box(margin=(36, 32, 36, 24), gap=0, role="canvas")
            content.addWidget(page)
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            sc.setWidget(wrap)
            self.pages.addWidget(sc)
        nav.addStretch()
        self.status = label("Ready", "success")
        status, sl = box(margin=(14, 0, 0, 0), gap=6)
        row(sl, label("●", "success"), self.status, None, gap=7)
        sl.addWidget(label("yt-dlp   " + VERSION, "caption"))
        nav.addWidget(status)
        for key, fn in [
            ("F1", self.open_guide),
            ("Ctrl+L", self.focus_link),
            ("Ctrl+Return", self.start_shortcut),
            ("Ctrl+,", self.home.edit),
            ("Ctrl+1", lambda: self.show_page(0)),
            ("Ctrl+2", lambda: self.show_page(1)),
            ("Ctrl+3", lambda: self.show_page(2)),
            ("Ctrl+4", lambda: self.show_page(5)),
            ("Ctrl+5", lambda: self.show_page(6)),
            ("Ctrl+B", self.home.plan_batch),
            ("Ctrl+I", self.home.inspect),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.show_page(0)

    def focus_link(self):
        self.show_page(0)
        self.home.sources.setFocus()
        self.home.sources.selectAll()

    def start_shortcut(self):
        if self.pages.currentIndex() == 0:
            self.home.dispatch()

    def show_page(self, i):
        self.pages.setCurrentIndex(i)
        self.nav.button(i).setChecked(True)
        for b in self.nav.buttons():
            b.setIcon(QIcon(vector(b.property("glyph"), MINT if b.isChecked() else SOFT, 20)))
        if i == 2:
            self.refresh_history()
        if i == 3:
            self.refresh_profiles()
        if i == 5:
            self.library.refresh()

    def warn(self, text):
        d = QMessageBox(QMessageBox.Warning, "Downlink", "", QMessageBox.Ok, self)
        d.setTextFormat(Qt.PlainText)
        d.setText(text)
        d.exec()

    def history_page(self):
        page, p = box(gap=16)
        row(
            p,
            label("History", "title"),
            None,
            button("Clear history", self.clear_history, "close", "flat"),
        )
        self.search = field("Find a source, filename, folder, date or status")
        self.search.textChanged.connect(self.refresh_history)
        p.addWidget(self.search)
        self.htable = table(["Source", "Output", "Date", "Status"])
        self.htable.doubleClicked.connect(self.details)
        p.addWidget(self.htable, 1)
        self.history_hint = label("", "muted")
        self.history_hint.setWordWrap(True)
        p.addWidget(self.history_hint)
        self.retry = button("Load for retry", self.restore, "history")
        self.reveal = button("Open folder", self.open_folder, "folder")
        self.detail = button("Details", self.details, "file")
        row(p, self.detail, None, self.retry, self.reveal)
        self.htable.itemSelectionChanged.connect(self.history_buttons)
        return page

    def refresh_history(self):
        q = self.search.text().lower()
        self.htable.setRowCount(0)
        self.records = []
        for r in self.store.history():
            values = [r[k] for k in ("title", "mode", "created", "status")]
            if q in " ".join([*values, r["folder"], *json.loads(r["files"])]).lower():
                self.records.append(r)
                insert(self.htable, values)
        self.htable.selectRow(0)
        self.history_buttons()

    def selected(self):
        i = self.htable.currentRow()
        return self.records[i] if i >= 0 else None

    def history_buttons(self):
        r = self.selected()
        available = bool(r and (r["id"] in self.sessions or r["snapshot"] != "null"))
        self.retry.setEnabled(available)
        self.reveal.setEnabled(bool(r))
        self.detail.setEnabled(bool(r))
        self.history_hint.setText(
            "No matching jobs."
            if not r
            else "Local export. Use the media library to play or convert the file."
            if r["mode"] == "Export"
            else "This job can be restored for review before running again."
            if available
            else "Private or advanced settings were kept in memory only. Re-enter them to retry."
        )

    def details(self):
        r = self.selected()
        if not r:
            return
        lines = [
            r["created"] + "    " + r["status"],
            "FFmpeg" if r["mode"] == "Export" else "yt-dlp " + r["engine"],
            r["folder"],
            *json.loads(r["files"]),
            "",
            *self.logs.get(r["id"], []),
        ]
        text_dialog(self, "Job details", "\n".join(lines), False)

    def restore(self):
        r = self.selected()
        if not r:
            return
        job = self.sessions.get(r["id"]) or Job(**json.loads(r["snapshot"]))
        self.home.load(job)
        self.show_page(0)

    def open_folder(self):
        r = self.selected()
        if r:
            files = json.loads(r["files"])
            folder = Path(files[-1]).parent if files else Path(r["folder"])
            if not folder.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                self.warn("Could not open this folder.")

    def clear_history(self):
        if confirm(
            self,
            "Clear history",
            "Remove all finished history and media library records? Files, watchlists and archives will be kept.",
        ):
            for r in self.store.history():
                for cache in (self.sessions, self.files, self.logs, self.metrics):
                    cache.pop(r["id"], None)
            self.store.clear()
            self.library.refresh()
            if not self.running:
                self.log.clear()
            self.refresh_history()

    def profiles_page(self):
        page, p = box(gap=16)
        row(
            p,
            label("Profiles", "title"),
            None,
            button("Save current settings", self.save_profile, "profile"),
        )
        p.addWidget(label("Reuse output settings and advanced options with new sources.", "muted"))
        self.profiles = QListWidget()
        self.profiles.itemDoubleClicked.connect(self.load_profile)
        p.addWidget(self.profiles, 1)
        row(
            p,
            button("Delete", self.delete_profile, "close"),
            None,
            button("Apply profile", self.load_profile, "check", "primary", INK),
        )
        return page

    def refresh_profiles(self):
        self.saved = self.store.profiles()
        self.profiles.clear()
        self.profiles.addItems(list(self.saved))
        self.profiles.setCurrentRow(0)

    def save_profile(self):
        name, ok = QInputDialog.getText(self, "Save profile", "Profile name")
        name = name.strip()
        if ok and name:
            if name in self.store.profiles() and not confirm(
                self, "Replace profile", "Replace settings for " + name + "?"
            ):
                return
            try:
                self.store.save(name, self.home.job())
            except ValueError as exc:
                self.warn(str(exc))
                return
            self.show_page(3)
            self.profiles.setCurrentRow(list(self.saved).index(name))

    def load_profile(self):
        item = self.profiles.currentItem()
        if item and confirm(
            self, "Apply profile", "Replace current settings and keep the source links?"
        ):
            self.home.load(Job(**self.saved[item.text()]), True)
            self.show_page(0)

    def delete_profile(self):
        item = self.profiles.currentItem()
        if item and confirm(self, "Remove profile", "Remove " + item.text() + "?"):
            self.store.delete(item.text())
            self.refresh_profiles()

    def open_guide(self):
        if not QDesktopServices.openUrl(QUrl(GUIDE_URL)):
            text_dialog(self, "Open the user guide in your browser", GUIDE_URL)

    def tools_page(self):
        page, p = box(gap=16)
        guide = button("User guide", self.open_guide, "link")
        guide.setToolTip("Open the user guide on GitHub in your browser (F1)")
        row(p, label("Engine & tools", "title"), None, guide)
        card, c = box(margin=22, gap=14, role="card")
        row(c, label("yt-dlp", "section"), label(VERSION, "pill"), None)
        c.addWidget(
            label(
                f"{len(OPTIONS)} options   ·   {len(INDEX)} spellings   ·   Python {sys.version.split()[0]}",
                "muted",
            )
        )
        for name in ["ffmpeg", "ffprobe", "node", "deno", "yt-dlp-ejs"]:
            if name == "yt-dlp-ejs":
                try:
                    value = version(name)
                except PackageNotFoundError:
                    value = None
            else:
                value = shutil.which(name)
            val = label(value or "Not found", "muted")
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row(c, label(name), None, val)
        p.addWidget(card)
        info = label(
            "The app uses its own pinned yt-dlp package. Node is enabled automatically in media presets when available. CLI mode follows your advanced options.",
            "muted",
        )
        info.setWordWrap(True)
        p.addWidget(info)
        row(
            p,
            button("Extractors", lambda: self.tool("--list-extractors")),
            button("Providers", lambda: self.tool("--ap-list-mso")),
            button("Network clients", lambda: self.tool("--list-impersonate-targets")),
            button("CLI help", lambda: self.tool("--help")),
            None,
        )
        p.addSpacing(12)
        p.addWidget(label("Keyboard shortcuts", "section"))
        for key, title in [
            ("F1", "Open the online user guide"),
            ("Ctrl + L", "Focus sources"),
            ("Ctrl + Enter", "Queue download from the new download page"),
            ("Ctrl + ,", "Advanced options"),
            ("Ctrl + 1 / 2 / 3", "New download, queue, history"),
            ("Ctrl + 4 / 5", "Media library, watchlist"),
            ("Ctrl + B / I", "Batch planner, source studio"),
        ]:
            row(p, label(title, "muted"), None, label(key))
        p.addStretch()
        return page

    def tool(self, flag):
        self.enqueue(Job([], str(Path.home()), mode="CLI", extra=[[flag]]))

    def closeEvent(self, event):
        if self.pending and not self.closing:
            if not confirm(
                self,
                "Quit Downlink",
                "Stop current work? Unfinished jobs will appear in History for manual recovery.",
            ):
                event.ignore()
                return
            self.closing = True
        if self.running:
            for worker in list(self.workers.values()):
                worker.cancel()
            event.ignore()
            return
        self.watchlist.timer.stop()
        self.timer.stop()
        self.store.db.close()
        event.accept()
