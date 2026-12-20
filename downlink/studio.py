"""Metadata-only inspection and non-destructive edits to a draft."""

import re
import shutil
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHeaderView,
    QListWidget,
    QListWidgetItem,
    QSlider,
    QTabWidget,
    QVBoxLayout,
)

from .engine import Runner
from .model import canonical
from .style import Combo, box, button, field, label, row


def size_text(n):
    if not n:
        return "Unknown"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return f"{n:.1f} {unit}"
        n /= 1024


def clock(seconds):
    s = int(seconds or 0)
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02}"


def seconds(text):
    if not re.fullmatch(r"(?:\d+:){0,2}\d+(?:\.\d+)?", text):
        raise ValueError("Use seconds or hours, minutes and seconds.")
    result = 0
    for i, part in enumerate(text.split(":")):
        value = float(part)
        if i and value >= 60:
            raise ValueError("Minutes and seconds must be below 60.")
        result = result * 60 + value
        if result > 1e9:
            raise ValueError("Time is outside the supported range.")
    return result


def slim(data):
    item = {
        k: data.get(k) for k in ("playlist_index", "title", "id", "duration", "uploader", "live_status")
    }
    item["formats"] = [
        {
            k: f.get(k)
            for k in (
                "format_id",
                "resolution",
                "height",
                "ext",
                "fps",
                "language",
                "vcodec",
                "acodec",
                "filesize",
                "filesize_approx",
                "tbr",
            )
        }
        for f in data.get("formats") or []
        if f.get("format_id") and not (f.get("acodec") == "none" and f.get("vcodec") == "none")
    ]
    for key in ("subtitles", "automatic_captions"):
        item[key] = list(data.get(key) or {})
    item["chapters"] = [
        (ch.get("title"), ch.get("start_time"), ch.get("end_time"))
        for ch in data.get("chapters") or []
        if ch.get("end_time") is not None and ch.get("start_time") is not None
    ]
    return item


def stream_size(fmt, duration):
    return (
        fmt.get("filesize")
        or fmt.get("filesize_approx")
        or ((fmt.get("tbr") or 0) * (duration or 0) * 125)
    )


def stream_id(fmt):
    # Avoid interpreting a format ID like "mp4" as a request for any MP4.
    value = fmt["format_id"]
    if re.fullmatch(r"[A-Za-z0-9_.-]+", value) and not value.isdigit():
        return f"b*[format_id={value}]"
    return value


def paired(fmt, audio, duration):
    selector = stream_id(fmt)
    size = stream_size(fmt, duration)
    if fmt.get("acodec") == "none" and audio:
        selector += "+" + stream_id(audio)
        second = stream_size(audio, duration)
        size = size + second if size and second else 0
    return selector, size


def amended(rows, changes):
    names = {canonical(r) for r in changes}
    return [r[:] for r in rows if canonical(r) not in names] + changes


class Inspect(QDialog):
    def __init__(self, parent, job, autostart=True):
        from .home import table

        super().__init__(parent)
        self.setWindowTitle("Source studio")
        self.resize(980, 710)
        self.job = job
        self.running = False
        self.items = []
        self.changes = []
        self.staged = {}
        self.selector = ""
        self.details_index = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(13)
        self.state = label("Inspecting…", "pill")
        row(layout, label("Source studio", "title"), None, self.state)
        self.items_box = Combo()
        self.items_box.setMinimumContentsLength(15)
        self.items_box.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        self.items_box.setAccessibleName("Inspected entries")
        self.items_box.currentIndexChanged.connect(self.show_item)
        self.fetch = button("Load streams", self.expand, "search")
        row(layout, (self.items_box, 1), self.fetch)
        self.subtitle = label(
            "Preview up to 100 entries. Plugins and native configs are disabled.", "muted"
        )
        self.subtitle.setWordWrap(True)
        layout.addWidget(self.subtitle)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        video, v = box(margin=14)
        self.kind = Combo(["All streams", "Video with audio", "Video only", "Audio only"])
        self.query = field("Filter by codec, resolution, language or ID")
        self.query.textChanged.connect(self.render_streams)
        self.kind.currentIndexChanged.connect(self.render_streams)
        row(v, (self.query, 2), (self.kind, 1))
        self.table = table(
            ["ID", "Type", "Resolution", "FPS", "Video", "Audio", "Language", "Est. size"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self.estimate)
        v.addWidget(self.table, 1)
        self.audio = Combo()
        self.audio.setAccessibleName("Audio for video-only format")
        self.audio.currentIndexChanged.connect(self.estimate)
        row(v, label("Pair audio", "caption"), (self.audio, 1))
        self.total = label("", "success")
        self.total.setWordWrap(True)
        v.addWidget(self.total)
        self.tabs.addTab(video, "Streams")
        clip, c = box(margin=18)
        self.chapter = Combo()
        self.chapter.activated.connect(self.select_chapter)
        c.addWidget(label("Select a chapter or enter a time range", "section"))
        c.addWidget(self.chapter)
        self.start = field("Start")
        self.end = field("End")
        self.sliders = []
        for name, edit in [("Start", self.start), ("End", self.end)]:
            slider = QSlider(Qt.Horizontal)
            slider.setAccessibleName(name + " time")
            slider.valueChanged.connect(lambda n, e=edit: e.setText(clock(n)))
            edit.setMaximumWidth(140)
            edit.editingFinished.connect(lambda e=edit, s=slider: self.sync(e, s))
            self.sliders.append(slider)
            row(c, label(name, "muted"), (slider, 1), edit)
        self.precise = QCheckBox("Force keyframes at cuts for greater accuracy (re-encodes video)")
        c.addWidget(self.precise)
        tip = label(
            "FFmpeg is required. A clip replaces existing section rules. With default names, each clip gets a time suffix.",
            "muted",
        )
        tip.setWordWrap(True)
        c.addWidget(tip)
        c.addStretch()
        self.tabs.addTab(clip, "Clip")
        captions, sub = box(margin=14)
        self.languages = QListWidget()
        self.languages.setAccessibleName("Select subtitle languages")
        self.lang_search = field("Search subtitle languages")
        self.lang_search.textChanged.connect(lambda s: self.filter_list(self.languages, s))
        sub.addWidget(self.lang_search)
        sub.addWidget(self.languages, 1)
        self.embed = QCheckBox("Embed in media when supported")
        self.embed.setEnabled(job.mode == "Video")
        sub.addWidget(self.embed)
        self.tabs.addTab(captions, "Captions")
        playlist, p = box(margin=14)
        self.entries = QListWidget()
        self.entries.setAccessibleName("Playlist selection")
        self.entries.itemChanged.connect(self.selection_count)
        self.search = field("Search titles and uploaders")
        self.search.textChanged.connect(lambda s: self.filter_list(self.entries, s))
        row(
            p,
            (self.search, 1),
            button("Select visible", lambda: self.mark(True)),
            button("Clear visible", lambda: self.mark(False)),
        )
        p.addWidget(self.entries, 1)
        self.selected_count = label("Select entries from one playlist.", "muted")
        p.addWidget(self.selected_count)
        self.tabs.addTab(playlist, "Playlist")
        self.error = label("", "error")
        self.error.setWordWrap(True)
        self.error.setMaximumHeight(54)
        layout.addWidget(self.error)
        self.kept = label("", "success")
        self.kept.hide()
        self.clear_kept = button("Clear", self.clear_staged, role="flat")
        self.clear_kept.hide()
        row(layout, self.kept, None, self.clear_kept)
        self.keep = button("Keep and continue", lambda: self.apply(keep=True), "add")
        self.use = button("Use format", lambda: self.apply(), role="primary")
        self.cancel = button("Cancel", self.reject)
        self.scope = label("", "caption")
        self.scope.setWordWrap(True)
        row(layout, (self.scope, 1), self.cancel, self.keep, self.use)
        self.tabs.currentChanged.connect(self.actions)
        self.actions()
        if autostart:
            self.run(job, True)

    @property
    def item(self):
        i = self.items_box.currentIndex()
        return self.items[i] if i >= 0 else {}

    def run(self, job, mode):
        self.running = True
        self.state.setText("Inspecting…")
        self.error.clear()
        self.cancel.setText("Cancel")
        self.actions()
        self.runner = Runner(job, mode, self)
        self.runner.metadata.connect(self.metadata)
        self.runner.message.connect(lambda line: self.error.setText(line[:240]))
        self.runner.done.connect(self.complete)
        self.runner.start()

    def expand(self):
        index = self.item.get("playlist_index")
        if not index or self.running:
            return
        self.details_index = self.items_box.currentIndex()
        self.run(
            replace(
                self.job,
                extra=amended(self.job.extra, [["--playlist-items", str(index)], ["--yes-playlist"]]),
            ),
            "detail",
        )

    def metadata(self, data):
        item = slim(data)
        if self.details_index is not None:
            old = self.items[self.details_index]
            if old["id"] and item["id"] != old["id"]:
                self.error.setText("The playlist changed. Inspect again before choosing a stream.")
                return
            item["playlist_index"] = old["playlist_index"]
            self.items[self.details_index] = item
            self.show_item(self.details_index)
            return
        if len(self.items) >= 100:
            return
        self.items.append(item)
        title = str(item["title"] or item["id"] or "Untitled")[:160]
        index = item["playlist_index"]
        self.items_box.addItem(f"{index or len(self.items)}   ·   {title}")
        if index and len(self.job.sources) == 1:
            entry = QListWidgetItem(
                f"{index}    {title}     {item['uploader'] or ''}   {clock(item['duration']) if item['duration'] else ''}"
            )
            entry.setData(Qt.UserRole, index)
            entry.setCheckState(Qt.Unchecked)
            self.entries.addItem(entry)
            self.actions()
            if self.entries.count() == 1:
                self.tabs.setTabEnabled(3, True)
                self.tabs.setCurrentIndex(3)
            self.selection_count()

    def show_item(self, i):
        if i < 0:
            return
        item = self.items[i]
        dur = item["duration"]
        self.subtitle.setText(
            "   ·   ".join(
                str(x)
                for x in (
                    item["uploader"],
                    clock(dur) if dur else None,
                    item["live_status"],
                    f"{len(item['formats'])} streams",
                    f"{len(item['chapters'])} chapters",
                )
                if x
            )
        )
        self.chapter.clear()
        self.chapter.addItem("Custom range")
        for title, a, b in item["chapters"]:
            self.chapter.addItem(f"{clock(a)} – {clock(b)}     {title}")
        for s in self.sliders:
            s.setRange(0, int(dur or 3600))
        self.set_range(0, dur or 30)
        self.languages.clear()
        self.lang_search.clear()
        for key, source in [("subtitles", "Human"), ("automatic_captions", "Automatic")]:
            for lang in item[key]:
                entry = QListWidgetItem(f"{lang}     ·     {source}")
                entry.setData(Qt.UserRole, (key, lang))
                entry.setCheckState(Qt.Unchecked)
                self.languages.addItem(entry)
        self.audio.clear()
        for f in reversed(item["formats"]):
            if f["vcodec"] == "none":
                self.audio.addItem(
                    "   ·   ".join(
                        str(x)
                        for x in (
                            f["format_id"],
                            f["language"],
                            f["ext"],
                            f["acodec"],
                            size_text(stream_size(f, dur)),
                        )
                        if x
                    ),
                    f,
                )
        self.audio.addItem("No additional audio", None)
        self.render_streams()
        self.actions()

    def render_streams(self):
        from .home import insert

        self.table.setRowCount(0)
        for f in reversed(self.item.get("formats", [])):
            kind = 3 if f["vcodec"] == "none" else 2 if f["acodec"] == "none" else 1
            if self.kind.currentIndex() not in (0, kind):
                continue
            values = [
                f[k] or "—"
                for k in ("format_id", "ext", "resolution", "fps", "vcodec", "acodec", "language")
            ]
            if self.query.text().lower() not in " ".join(map(str, values)).lower():
                continue
            insert(self.table, [*values, size_text(stream_size(f, self.item["duration"]))])
            self.table.item(self.table.rowCount() - 1, 0).setData(Qt.UserRole, f)
        self.table.selectRow(0)
        self.estimate()

    def estimate(self):
        i = self.table.currentRow()
        item = self.table.item(i, 0) if i >= 0 else None
        fmt = item.data(Qt.UserRole) if item else None
        self.audio.setEnabled(bool(fmt and fmt["acodec"] == "none"))
        self.selector = ""
        if fmt:
            self.selector, size = paired(fmt, self.audio.currentData(), self.item.get("duration"))
            text = f"Selector  {self.selector}     ·     Estimated transfer  {size_text(size)}"
            try:
                folder = Path(self.job.folder)
                disk = shutil.disk_usage(next(d for d in (folder, *folder.parents) if d.is_dir()))
                text += "     ·     Free  " + size_text(disk.free)
                if size > disk.free:
                    text += "    ·    Insufficient disk space"
            except (OSError, StopIteration):
                pass
            self.total.setText(text)
        else:
            self.total.setText("No matching formats. Try Load streams for a playlist entry.")
        self.actions()

    def actions(self):
        idx = self.tabs.currentIndex()
        index = self.item.get("playlist_index")
        self.use.setText(["Use format", "Apply clip", "Use captions", "Use selection"][idx])
        self.scope.setText(
            "Applies to checked playlist entries."
            if idx == 3
            else f"Applies only to playlist item {index}."
            if index and len(self.job.sources) == 1
            else "Applies to all links in this draft. Format IDs can differ."
            if len(self.job.sources) > 1
            else "Updates the current draft."
        )
        self.fetch.setVisible(
            bool(index and len(self.job.sources) == 1 and not self.item.get("formats"))
        )
        self.fetch.setEnabled(not self.running)
        self.use.setEnabled(
            not self.running
            and bool(self.item)
            and (idx != 0 or bool(self.selector))
            and (idx != 3 or bool(self.entries.count()))
        )

        self.keep.setEnabled(self.use.isEnabled() and idx != 3)
        self.items_box.setEnabled(not self.staged and self.details_index is None)
        if self.staged:
            self.use.setText("Apply choices")
            self.use.setEnabled(not self.running)
            self.scope.setText("Keep each tab you want to include. Apply saves the listed choices.")
        self.tabs.setTabEnabled(3, not self.staged and bool(self.entries.count()))

    def clear_staged(self):
        self.staged.clear()
        self.kept.hide()
        self.clear_kept.hide()
        self.actions()

    def sync(self, edit, slider):
        try:
            n = seconds(edit.text())
        except ValueError:
            return
        slider.blockSignals(True)
        slider.setValue(min(int(n), slider.maximum()))
        slider.blockSignals(False)

    def set_range(self, start, end):
        for edit, slider, value in zip([self.start, self.end], self.sliders, [start, end]):
            edit.setText(clock(value) if int(value) == value else str(value))
            self.sync(edit, slider)

    def select_chapter(self, i):
        if i:
            self.set_range(*self.item["chapters"][i - 1][1:])

    def filter_list(self, lst, text):
        for i in range(lst.count()):
            obj = lst.item(i)
            obj.setHidden(text.lower() not in obj.text().lower())

    def mark(self, checked):
        self.entries.blockSignals(True)
        for i in range(self.entries.count()):
            obj = self.entries.item(i)
            if not obj.isHidden():
                obj.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.entries.blockSignals(False)
        self.selection_count()

    def checked(self, lst):
        return [
            lst.item(i).data(Qt.UserRole)
            for i in range(lst.count())
            if lst.item(i).checkState() == Qt.Checked
        ]

    def selection_count(self):
        self.selected_count.setText(
            f"{len(self.checked(self.entries))} selected   ·   {self.entries.count()} available"
        )

    def apply(self, keep=False):
        if self.staged and not keep:
            self.changes = []
            for change in self.staged.values():
                self.changes = amended(self.changes, change)
            self.accept()
            return
        idx = self.tabs.currentIndex()
        rows = []
        selected = []
        if idx == 3:
            selected = self.checked(self.entries)
            if not selected:
                self.error.setText("Check at least one playlist entry.")
                return
        elif self.item.get("playlist_index") and len(self.job.sources) == 1:
            selected = [self.item["playlist_index"]]
        if selected:
            rows += [["--yes-playlist"], ["--playlist-items", ",".join(map(str, selected))]]
        if idx == 0:
            rows.append(["--format", self.selector])
        elif idx == 1:
            try:
                a, b = seconds(self.start.text()), seconds(self.end.text())
                if not 0 <= a < b or self.item["duration"] and b > self.item["duration"]:
                    raise ValueError("The clip must end after its start and within the source duration.")
            except ValueError as exc:
                self.error.setText(str(exc))
                return
            rows.append(["--download-sections", f"*{a:.3f}-{b:.3f}"])
            if self.precise.isChecked():
                rows.append(["--force-keyframes-at-cuts"])
            if "--output" not in self.job.keys:
                rows.append(["--output", "%(title)s [%(id)s] %(section_start)s-%(section_end)s.%(ext)s"])
        elif idx == 2:
            tracks = self.checked(self.languages)
            if not tracks:
                self.error.setText("Choose at least one caption language.")
                return
            rows.append(["--sub-langs", ",".join(dict.fromkeys(re.escape(lang) for _, lang in tracks))])
            for kind, flag in [("subtitles", "subs"), ("automatic_captions", "auto-subs")]:
                rows.append(
                    ["--write-" + flag if any(k == kind for k, _ in tracks) else "--no-write-" + flag]
                )
            if self.embed.isChecked():
                rows.append(["--embed-subs"])
        if keep:
            self.error.clear()
            self.staged[idx] = rows
            self.kept.setText(
                "Included    ·    " + "    +    ".join(self.tabs.tabText(i) for i in self.staged)
            )
            self.kept.show()
            self.clear_kept.show()
            self.actions()
        else:
            self.changes = rows
            self.accept()

    def complete(self, status):
        self.running = False
        if self.details_index is not None and self.item.get("formats"):
            self.tabs.setCurrentIndex(0)
        self.details_index = None
        self.state.setText(f"{status}  ·  {len(self.items)} entries")
        self.cancel.setText("Close")
        self.actions()
        if self.runner.cancelled:
            super().reject()

    def reject(self):
        if self.running:
            self.state.setText("Stopping…")
            self.runner.cancel()
        else:
            super().reject()
