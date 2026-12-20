from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QHeaderView,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .batch import Planner
from .editor import Customize, Editor, text_dialog
from .model import MODES, Job, canonical
from .studio import Inspect, amended
from .style import INK, MINT, SOFT, Combo, box, button, confirm, field, glyph, label, row, vector


def table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setShowGrid(False)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(42)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    return t


def insert(t, values):
    i = t.rowCount()
    t.insertRow(i)
    for j, value in enumerate(values):
        item = QTableWidgetItem(str(value))
        t.setItem(i, j, item)


class Home(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setAcceptDrops(True)
        self.extra = []
        self.native = False
        self.plugins = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        row(
            layout,
            label("New download", "title"),
            None,
            button("Save profile", window.save_profile, "profile"),
        )
        source, a = box(margin=(22, 17, 22, 20), gap=12, role="card")
        row(
            a,
            glyph("link", MINT, 21),
            label("Source", "section"),
            None,
            button("Import file", self.load_file, "file", "flat"),
            button("Paste", self.paste, "paste", "flat", MINT),
        )
        self.sources = QPlainTextEdit()
        self.sources.setPlaceholderText("Paste a video or playlist URL, one per line")
        self.sources.setAccessibleName("Source links")
        self.sources.setFixedHeight(80)
        self.sources.setTabChangesFocus(True)
        self.sources.textChanged.connect(self.count)
        a.addWidget(self.sources)
        self.playlist = QCheckBox("Download full playlist")
        self.counter = label("", "caption")
        self.batch = button("Batch planner", self.plan_batch, "queue")
        row(a, self.playlist, None, self.counter, self.batch, button("Inspect", self.inspect, "search"))
        layout.addWidget(source)
        output, b = box(margin=(22, 20, 22, 22), gap=15, role="card")
        row(
            b,
            glyph("download", MINT, 21),
            label("Output", "section"),
            None,
            button("Customize", self.customize, "tune", "flat"),
        )
        self.group = QButtonGroup(self)
        bar, h = box(True, 5, 4, "segment")
        for mode in MODES:
            btn = button(
                mode,
                lambda checked, m=mode: self.select(m) if m != self.mode else None,
                mode.lower(),
                "seg",
            )
            btn.setCheckable(True)
            btn.setProperty("mode", mode)
            self.group.addButton(btn)
            h.addWidget(btn, 1)
        b.addWidget(bar)
        self.quality = Combo()
        self.container = Combo()
        self.ql = label("Quality", "caption")
        self.cl = label("Container", "caption")
        self.fields, f = box(gap=7)
        row(f, (self.ql, 1), (self.cl, 1), gap=16)
        row(f, (self.quality, 1), (self.container, 1), gap=16)
        b.addWidget(self.fields)
        self.cli = label(
            "CLI mode runs advanced options without media presets. The destination is the working directory.",
            "muted",
        )
        self.cli.setWordWrap(True)
        b.addWidget(self.cli)
        self.auto = QCheckBox("Include automatic captions")
        b.addWidget(self.auto)
        dest, d = box(gap=7)
        d.addWidget(label("Save to", "caption"))
        self.folder = field("Destination folder")
        self.folder.setText(
            QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
            or str(Path.home() / "Downloads")
        )
        row(d, (self.folder, 1), button("Browse", self.browse, "folder"))
        b.addWidget(dest)
        layout.addWidget(output)
        self.advanced = button("Advanced options", self.edit, "tune", "flat")
        self.runbtn = button("Download", self.dispatch, "download", "primary", INK)
        row(
            layout,
            self.advanced,
            None,
            button("Command", self.preview, "cli", "flat"),
            button("Simulate", lambda: self.dispatch(simulate=True), "play"),
            self.runbtn,
        )
        layout.addStretch()
        self.select("Video")

    def select(self, mode):
        self.mode = mode
        for btn in self.group.buttons():
            m = btn.property("mode")
            btn.setChecked(mode == m)
            btn.setIcon(QIcon(vector(m.lower(), MINT if mode == m else SOFT)))
        names = {
            "Video": ("Preferred quality", "Container"),
            "Audio": ("Audio quality", "Format"),
            "Subtitles": ("Language", "Format"),
            "Metadata": ("Files", "Comments"),
        }
        self.fields.setVisible(mode != "CLI")
        self.cli.setVisible(mode == "CLI")
        self.playlist.setVisible(mode != "CLI")
        self.auto.setVisible(mode == "Subtitles")
        self.runbtn.setText("Run job" if mode == "CLI" else "Download")
        for widget, lbl, caption, values in zip(
            [self.quality, self.container], [self.ql, self.cl], names.get(mode, ("", "")), MODES[mode]
        ):
            lbl.setText(caption)
            widget.setAccessibleName(caption)
            widget.clear()
            widget.addItems(values)

    def count(self):
        n = len(self.links())
        self.counter.setText(f"{n} links" if n > 1 else "")

    def links(self):
        return [
            s.strip()
            for s in self.sources.toPlainText().splitlines()
            if s.strip() and s.strip()[0] not in "#;]"
        ]

    def paste(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.sources.appendPlainText(text)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if Path(path).suffix.lower() in (".txt", ".json"):
                    self.import_source(path)
            elif url.scheme() in ("http", "https"):
                self.sources.appendPlainText(url.toString())
        event.acceptProposedAction()

    def plan_batch(self):
        if not self.links():
            self.sources.setFocus()
            self.window.warn("Paste links or import a text file to plan a batch.")
            return
        d = Planner(self)
        if d.exec():
            self.window.enqueue_many(d.jobs, d.when, d.retry.currentIndex())
        d.deleteLater()

    def load_file(self):
        path = QFileDialog.getOpenFileName(
            self, "Open batch file or info JSON", "", "Sources (*.txt *.json);;All files (*)"
        )[0]
        self.import_source(path)

    def import_source(self, path):
        if path:
            try:
                if path.lower().endswith(".json"):
                    self.extra = [r for r in self.extra if r[0] != "--load-info-json"] + [
                        ["--load-info-json", path]
                    ]
                    self.update_options()
                else:
                    self.sources.appendPlainText(Path(path).read_text(encoding="utf-8-sig"))
            except (ValueError, OSError) as exc:
                self.window.warn(str(exc))

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Select download directory", self.folder.text())
        if path:
            self.folder.setText(path)

    def job(self):
        return Job(
            self.links(),
            str(Path(self.folder.text()).expanduser()),
            self.mode,
            self.quality.currentText(),
            self.container.currentText(),
            self.playlist.isChecked(),
            self.auto.isChecked(),
            [r[:] for r in self.extra],
            self.native,
            self.plugins,
        )

    def load(self, job, keep_links=False):
        if not keep_links:
            self.sources.setPlainText("\n".join(job.sources))
        self.select(job.mode)
        self.quality.setCurrentText(job.quality)
        self.container.setCurrentText(job.container)
        self.folder.setText(job.folder)
        self.auto.setChecked(job.auto)
        self.playlist.setChecked(job.playlist)
        self.extra = [r[:] for r in job.extra]
        self.native = job.native
        self.plugins = job.plugins
        self.update_options()

    def update_options(self):
        n = len(self.extra) + self.native + self.plugins
        self.advanced.setText("Advanced options" + (f"  ·  {n}" if n else ""))
        self.advanced.setToolTip(", ".join(r[0] for r in self.extra))

    def customize(self):
        d = Customize(self, self.extra)
        if d.exec():
            self.extra = d.rows
            self.update_options()

    def edit(self):
        d = Editor(self, self.job())
        if d.exec():
            self.extra = d.rows
            self.native = d.native.isChecked()
            self.plugins = d.plugins.isChecked()
            self.update_options()

    def preview(self):
        job = self.job()
        text_dialog(self, "Command preview  ·  private values masked", job.preview())

    def inspect(self):
        job = self.job()
        try:
            job.validate(True)
        except ValueError as exc:
            self.window.warn(str(exc))
            return
        if job.review and not confirm(
            self,
            "Inspect sources",
            "Only inspection-compatible options will apply. Check these settings before continuing.\n\n"
            + "\n".join(job.review),
        ):
            return
        dialog = Inspect(self, job)
        if dialog.exec() and dialog.changes:
            self.extra = amended(self.extra, dialog.changes)
            if ["--yes-playlist"] in dialog.changes:
                self.playlist.setChecked(True)
                if self.mode != "CLI":
                    self.extra = [
                        r for r in self.extra if canonical(r) not in {"--yes-playlist", "--no-playlist"}
                    ]
            self.update_options()
            self.counter.setText("Applied")
        dialog.deleteLater()

    def dispatch(self, checked=False, simulate=False):
        job = self.job()
        job.simulate = simulate
        if job.needs_input:
            job.stdin_file = QFileDialog.getOpenFileName(self, "Choose input to pipe to yt-dlp")[0]
            if not job.stdin_file:
                return
        if job.binary and not simulate:
            job.stdout_file = QFileDialog.getSaveFileName(
                self, "Choose a new file for the media stream", job.folder + "/stream.bin"
            )[0]
            if not job.stdout_file:
                return
        try:
            job.validate()
        except ValueError as exc:
            self.window.warn(str(exc))
            return
        if job.review and not confirm(
            self,
            "Review settings",
            "These settings may read private data, execute programs, change files or affect your account, even during simulation. Continue only if you trust them.\n\n"
            + "\n".join(job.review),
        ):
            return
        self.window.enqueue(job)
