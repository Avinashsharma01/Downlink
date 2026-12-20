"""Ordered option editor. Edits are applied only when the dialog is accepted."""

import shlex
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
)

from .catalog import GROUPS, INDEX, OPTIONS, parse_config
from .model import PRIVATE, canonical, sensitive
from .style import INK, Combo, box, button, confirm, field, label, row


def text_dialog(parent, title, text, copy=True):
    from PySide6.QtWidgets import QApplication

    d = QDialog(parent)
    d.setWindowTitle(title)
    d.resize(740, 410)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(22, 22, 22, 22)
    lay.addWidget(label(title, "section"))
    out = QPlainTextEdit(text)
    out.setReadOnly(True)
    lay.addWidget(out)
    h = row(lay, None, button("Close", d.accept))
    if copy:
        b = button("Copy", icon="paste")
        b.clicked.connect(lambda: (QApplication.clipboard().setText(text), b.setText("Copied")))
        h.insertWidget(1, b)
    d.exec()


class OptionDialog(QDialog):
    def __init__(self, parent, opt, values=None):
        super().__init__(parent)
        self.setWindowTitle(opt.key)
        self.setMinimumWidth(520)
        self.opt = opt
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)
        self.names = Combo(opt.names)
        self.names.setCurrentText(values[0] if values else opt.key)
        row(lay, (self.names, 1), label(opt.status.title(), "pill"))
        help_text = label(opt.help, "muted")
        help_text.setWordWrap(True)
        lay.addWidget(help_text)
        self.controls = []
        for i in range(opt.count):
            hint = (
                opt.metavar.split()[i]
                if len(opt.metavar.split()) == opt.count
                else (opt.metavar or "Value")
            )
            lay.addWidget(label(hint, "caption"))
            if opt.choices:
                f = Combo(opt.choices)
                if values:
                    f.setCurrentText(values[i + 1])
                lay.addWidget(f)
            else:
                f = field(hint)
                if values:
                    f.setText(values[i + 1])
                if opt.key in PRIVATE:
                    f.setEchoMode(QLineEdit.PasswordEchoOnEdit)
                if hint in ("FILE", "DIR", "PATH", "CERTFILE", "KEYFILE") and opt.key not in (
                    "--paths",
                    "--output",
                ):
                    row(
                        lay, (f, 1), button("Browse", lambda _, v=f, h=hint: self.browse(v, h), "folder")
                    )
                else:
                    lay.addWidget(f)
            self.controls.append(f)
        self.error = label("", "error")
        lay.addWidget(self.error)
        save = button("Save" if values else "Add option", self.save, role="primary")
        save.setAutoDefault(True)
        save.setDefault(True)
        row(lay, None, button("Cancel", self.reject), save)
        if self.controls:
            self.controls[0].setFocus()

    def browse(self, f, h):
        path = (
            QFileDialog.getExistingDirectory(self)
            if h == "DIR"
            else QFileDialog.getOpenFileName(self)[0]
        )
        if path:
            f.setText(path)

    def save(self):
        self.result_row = [
            self.names.currentText(),
            *(v.currentText() if isinstance(v, Combo) else v.text() for v in self.controls),
        ]
        try:
            self.opt.validate(self.result_row[1:])
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class Editor(QDialog):
    def __init__(self, parent, job):
        super().__init__(parent)
        self.setWindowTitle("Advanced options")
        self.resize(980, 700)
        self.rows = [r[:] for r in job.extra]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        row(
            layout,
            label("Advanced options", "title"),
            None,
            button("Import", self.load, "file"),
            button("Export", self.export, "download"),
        )
        self.search = field("Search flags, aliases or descriptions")
        self.group = Combo(["All groups", *GROUPS])
        row(layout, (self.search, 3), (self.group, 2))
        left, a = box(gap=8)
        right, b = box(gap=8)
        self.count = label("", "caption")
        a.addWidget(self.count)
        self.available = QListWidget()
        self.available.setAccessibleName("Available flags")
        self.available.itemDoubleClicked.connect(self.add)
        a.addWidget(self.available, 1)
        self.description = QPlainTextEdit()
        self.description.setReadOnly(True)
        self.description.setFixedHeight(106)
        a.addWidget(self.description)
        self.addbtn = button("Add option", self.add, "add")
        a.addWidget(self.addbtn)
        self.active = QListWidget()
        self.active.setAccessibleName("Active options, applied in order")
        self.active.itemDoubleClicked.connect(self.edit)
        self.active.setDragDropMode(QListWidget.InternalMove)
        self.active.model().rowsMoved.connect(self.reordered)
        b.addWidget(label("Applied after preset settings  ·  Drag to reorder", "caption"))
        b.addWidget(self.active, 1)
        row(
            b,
            button("Edit", self.edit),
            button("Up", lambda: self.move(-1)),
            button("Down", lambda: self.move(1)),
            button("Remove", self.remove),
            gap=5,
        )
        self.native = QCheckBox("Load native yt-dlp configuration")
        self.plugins = QCheckBox("Allow installed plugins")
        self.native.setChecked(job.native)
        self.plugins.setChecked(job.plugins)
        b.addWidget(self.native)
        b.addWidget(self.plugins)
        h = row(layout, (left, 1), (right, 1), gap=18)
        layout.setStretchFactor(h, 1)
        row(
            layout,
            button("Reset all", self.clear, role="flat"),
            None,
            button("Cancel", self.reject),
            button("Apply options", self.accept, "check", "primary", INK),
        )
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.add)
        self.group.currentIndexChanged.connect(self.filter)
        self.available.currentItemChanged.connect(self.describe)
        self.filter()
        self.refresh()
        self.search.setFocus()

    def filter(self):
        q = self.search.text().lower().strip()
        self.available.clear()
        matches = []
        for opt in OPTIONS:
            if self.group.currentIndex() and opt.group != self.group.currentText():
                continue
            if q and q not in " ".join((*opt.names, opt.group, opt.help)).lower():
                continue
            matches.append(opt)
        matches.sort(key=lambda opt: q not in opt.names)
        for opt in matches:
            names = "   ".join([opt.key, *[s for s in opt.names if s != opt.key]])
            item = QListWidgetItem(names + ("   ·   " + opt.status if opt.status != "public" else ""))
            item.setData(Qt.UserRole, opt.key)
            item.setToolTip(opt.help)
            self.available.addItem(item)
        self.count.setText(
            f"{len(matches)} options   ·   {sum(len(o.names) for o in matches)} spellings"
        )
        self.available.setCurrentRow(0)
        self.addbtn.setEnabled(bool(matches))

    def describe(self, item):
        self.description.setPlainText(INDEX[item.data(Qt.UserRole)].help if item else "")

    def refresh(self, index=-1):
        self.active.clear()
        for r in self.rows:
            item = QListWidgetItem(
                r[0] + ("   " + ("••••••" if sensitive(r) else shlex.join(r[1:])) if r[1:] else "")
            )
            item.setData(Qt.UserRole, r)
            item.setToolTip(INDEX[r[0]].help)
            self.active.addItem(item)
        self.active.setCurrentRow(index if index >= 0 else len(self.rows) - 1)

    def reordered(self):
        self.rows = [self.active.item(i).data(Qt.UserRole) for i in range(self.active.count())]

    def add(self):
        item = self.available.currentItem()
        if not item:
            return
        opt = INDEX[item.data(Qt.UserRole)]
        d = OptionDialog(self, opt)
        if d.exec():
            self.rows.append(d.result_row)
            self.refresh()

    def edit(self):
        i = self.active.currentRow()
        if i < 0:
            return
        d = OptionDialog(self, INDEX[self.rows[i][0]], self.rows[i])
        if d.exec():
            self.rows[i] = d.result_row
            self.refresh(i)

    def move(self, step):
        i = self.active.currentRow()
        if i >= 0 and 0 <= i + step < len(self.rows):
            self.rows.insert(i + step, self.rows.pop(i))
            self.refresh(i + step)

    def remove(self):
        i = self.active.currentRow()
        if i >= 0:
            self.rows.pop(i)
            self.refresh(min(i, len(self.rows) - 1))

    def clear(self):
        self.rows = []
        self.native.setChecked(False)
        self.plugins.setChecked(False)
        self.refresh()

    def load(self):
        name = QFileDialog.getOpenFileName(self, "Import yt-dlp options")[0]
        if not name:
            return
        try:
            added = parse_config(Path(name).read_text(encoding="utf-8-sig"))
            old = [canonical(r) for r in added if INDEX[r[0]].status == "deprecated"]
            detail = "\nDeprecated flags only produce warnings. " + ", ".join(old) if old else ""
            if confirm(
                self,
                "Import options",
                f"Append {len(added)} entries? Review values and order before running. Comments and source formatting are discarded."
                + detail,
            ):
                self.rows.extend(added)
                self.refresh()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Import failed", str(exc))

    def export(self):
        if any(sensitive(r) for r in self.rows):
            QMessageBox.warning(self, "Private settings", "Remove private arguments before exporting.")
            return
        name = QFileDialog.getSaveFileName(self, "Export advanced options", "yt-dlp.conf")[0]
        if name:
            try:
                Path(name).write_text("".join(shlex.join(r) + "\n" for r in self.rows), encoding="utf8")
            except OSError as exc:
                QMessageBox.warning(self, "Export failed", str(exc))


class Customize(QDialog):
    """A convenience view over the same ordered rows as the full option editor."""

    def __init__(self, parent, rows):
        super().__init__(parent)
        self.setWindowTitle("Customize output")
        self.setMinimumWidth(660)
        self.rows = [r[:] for r in rows]
        self.controls = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(label("Customize output", "section"))
        layout.addWidget(
            label(
                "Changes also appear in Advanced options. Repeated settings are edited there.", "muted"
            )
        )
        for fields in [
            [("--output", "Filename template", "%(title)s [%(id)s].%(ext)s")],
            [
                ("--format", "Format selector", "bv*+ba/b"),
                ("--format-sort", "Sort order", "res:1080,fps"),
            ],
            [
                ("--playlist-items", "Playlist items", "1,3,5:10"),
                ("--match-filters", "Match filter", "duration < 600"),
            ],
            [
                ("--download-sections", "Time range or chapter", "*00:15-01:20"),
                ("--sub-langs", "Subtitle languages", "en.*,hi"),
            ],
            [
                ("--limit-rate", "Speed limit", "2M"),
                ("--concurrent-fragments", "Concurrent fragments", "1"),
            ],
        ]:
            widgets = []
            for key, title, hint in fields:
                area, layout_field = box(gap=5)
                layout_field.addWidget(label(title, "caption"))
                v = field(hint)
                v.setAccessibleName(title)
                self.bind(key, v)
                layout_field.addWidget(v)
                widgets.append((area, 1))
            row(layout, *widgets, gap=14)
        for flags in [
            [
                ("--write-subs", "Save subtitles"),
                ("--embed-subs", "Embed subtitles"),
                ("--embed-thumbnail", "Embed cover art"),
            ],
            [
                ("--embed-metadata", "Embed metadata"),
                ("--split-chapters", "Split chapters"),
                ("--live-from-start", "Live from start"),
            ],
        ]:
            widgets = []
            for key, title in flags:
                check = QCheckBox(title)
                self.bind(key, check)
                widgets.append((check, 1))
            row(layout, *widgets)
        self.error = label("", "error")
        layout.addWidget(self.error)
        row(
            layout,
            None,
            button("Cancel", self.reject),
            button("Apply settings", self.save, "check", "primary", INK),
        )

    def bind(self, key, control):
        matches = [i for i, r in enumerate(self.rows) if canonical(r) == key]
        control.setToolTip(INDEX[key].help)
        if len(matches) > 1:
            control.setEnabled(False)
            if isinstance(control, QLineEdit):
                control.setText("Multiple entries")
            return
        i = matches[0] if matches else None
        if isinstance(control, QLineEdit):
            original = self.rows[i][1] if i is not None else ""
            control.setText(original)
        else:
            original = i is not None
            control.setChecked(original)
        self.controls[key] = (control, i, original)

    def save(self):
        rows = self.rows[:]
        for key, (control, i, original) in self.controls.items():
            value = control.text() if isinstance(control, QLineEdit) else control.isChecked()
            if value == original:
                continue
            if not value:
                if i is not None:
                    rows[i] = None
                continue
            values = [value] if isinstance(value, str) else []
            try:
                INDEX[key].validate(values)
            except ValueError as exc:
                self.error.setText(str(exc))
                control.setFocus()
                return
            if i is None:
                rows.append([key, *values])
            else:
                rows[i] = [rows[i][0], *values]
        self.rows = [r for r in rows if r]
        self.accept()
