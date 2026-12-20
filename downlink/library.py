"""Local-only media inspection and non-overwriting FFmpeg exports."""

import json
import math
import shutil
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QFileDialog, QPlainTextEdit, QProgressBar, QVBoxLayout, QWidget

from .home import insert, table
from .studio import clock, seconds, size_text
from .style import INK, Combo, button, field, label, row

AUDIO = {
    ".mp3",
    ".aac",
    ".m4a",
    ".ogg",
    ".opus",
    ".flac",
    ".wav",
    ".weba",
    ".aiff",
    ".alac",
    ".mka",
    ".wma",
}
VIDEO = {".mp4", ".m4v", ".mkv", ".webm", ".avi", ".mov", ".ts", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp"}
OUTPUTS = {
    "MP4   ·   H.264 + AAC": (
        ".mp4",
        [
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-crf",
            "20",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
        ],
    ),
    "MP4   ·   Share at 720p": (
        ".mp4",
        [
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "25",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
        ],
    ),
    "MKV   ·   Copy streams": (".mkv", ["-map", "0:v?", "-map", "0:a?", "-map", "0:s?", "-c", "copy"]),
    "MP3   ·   192 kbps": (".mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]),
    "M4A   ·   AAC": (".m4a", ["-vn", "-c:a", "aac", "-b:a", "192k"]),
    "FLAC   ·   Lossless": (".flac", ["-vn", "-c:a", "flac"]),
    "WAV   ·   PCM": (".wav", ["-vn", "-c:a", "pcm_s16le"]),
    "JPEG   ·   Frame at start": (".jpg", ["-frames:v", "1", "-q:v", "2", "-update", "1"]),
}


def export_args(src, dest, preset, start, end):
    ext, opts = OUTPUTS[preset]
    if not src.is_file():
        raise ValueError("The source is no longer available.")
    if dest.suffix.lower() != ext:
        raise ValueError(f"Choose a filename ending in {ext}.")
    if dest.exists() or dest.is_symlink():
        raise ValueError("Choose a new filename. Existing files are protected.")
    a = seconds(start or "0")
    b = seconds(end) if end else None
    if b is not None and b <= a:
        raise ValueError("End time must be after the start.")
    args = [
        "-nostdin",
        "-loglevel",
        "error",
        "-n",
        "-progress",
        "pipe:1",
        "-protocol_whitelist",
        "file,pipe",
    ]
    if a:
        args += ["-ss", str(a)]
    args += ["-i", str(src)]
    if b is not None:
        args += ["-t", str(b - a)]
    return [*args, *opts, str(dest)]


def describe(data):
    info = data.get("format", {})
    try:
        duration = float(info.get("duration", 0))
    except ValueError:
        duration = 0
    if not math.isfinite(duration):
        duration = 0
    result = [
        (clock(duration) if duration else "Unknown duration")
        + "    ·    "
        + info.get("format_long_name", "Media")
    ]
    for s in data.get("streams", []):
        parts = [s.get("codec_type", "").title(), s.get("codec_name"), s.get("tags", {}).get("language")]
        if s.get("width"):
            parts.append(f"{s['width']} × {s['height']}")
        if s.get("channels"):
            parts.append(f"{s['channels']} channels")
        if s.get("sample_rate"):
            parts.append(f"{s['sample_rate']} Hz")
        result.append("    ·    ".join(str(v) for v in parts if v))
    return "\n".join(result), duration


class MediaTools(QDialog):
    def __init__(self, parent, path):
        super().__init__(parent)
        self.setWindowTitle("Media tools")
        self.resize(660, 570)
        self.path = path
        self.duration = 0
        self.outputs = []
        self.busy = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(13)
        layout.addWidget(label("Media tools", "title"))
        name = label(path.name, "muted")
        name.setWordWrap(True)
        layout.addWidget(name)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setPlainText("Inspecting local file…")
        layout.addWidget(self.info, 1)
        self.preset = Combo(list(OUTPUTS))
        self.preset.setAccessibleName("Export format")
        if path.suffix.lower() in AUDIO:
            self.preset.setCurrentIndex(3)
        layout.addWidget(label("Export a copy", "section"))
        layout.addWidget(self.preset)
        self.start = field("Start · 00:00:00")
        self.end = field("End · full length")
        row(layout, (self.start, 1), (self.end, 1))
        self.notice = label(
            "Optional range in seconds or HH:MM:SS. Stream copy cuts at keyframes.", "muted"
        )
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setValue(0)
        layout.addWidget(self.bar)
        self.save = button("Export copy", self.choose, "download", "primary", INK)
        self.save.setEnabled(False)
        self.close_btn = button("Close", self.reject)
        row(layout, None, self.close_btn, self.save)
        self.probe = QProcess(self)
        self.probe.finished.connect(self.read_info)
        self.probe.errorOccurred.connect(lambda _: self.info.setPlainText("FFprobe is unavailable."))
        self.probe.start(
            "ffprobe",
            [
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ],
        )
        self.proc = QProcess(self)
        self.proc.finished.connect(self.complete)
        self.proc.errorOccurred.connect(self.failed)
        self.proc.readyReadStandardOutput.connect(self.progress)
        self.proc.readyReadStandardError.connect(self.read_error)

    def read_info(self, code, *_):
        try:
            data = json.loads(bytes(self.probe.readAllStandardOutput()))
            text, self.duration = describe(data)
            self.info.setPlainText(text)
            self.save.setEnabled(not code and bool(data.get("streams")))
        except (ValueError, TypeError):
            self.info.setPlainText("FFprobe could not identify any media in this file.")

    def choose(self):
        ext = OUTPUTS[self.preset.currentText()][0]
        proposed = self.path.with_name(self.path.stem + " - export" + ext)
        name = QFileDialog.getSaveFileName(
            self, "Export to a new file", str(proposed), f"Media (*{ext})"
        )[0]
        if name:
            self.export(Path(name))

    def export(self, dest):
        if self.busy:
            return
        start = self.start.text().strip()
        end = self.end.text().strip()
        try:
            args = export_args(self.path, dest, self.preset.currentText(), start, end)
            a = seconds(start or "0")
            if self.duration and a >= self.duration:
                raise ValueError("Choose a start time inside the file.")
            self.length = (seconds(end) if end else self.duration) - a
        except ValueError as exc:
            self.notice.setText(str(exc))
            return
        self.dest = dest
        self.busy = True
        self.cancelled = False
        self.error = ""
        self.notice.setText("Exporting…")
        self.bar.setValue(0)
        self.close_btn.setText("Stop export")
        for w in (self.start, self.end, self.preset, self.save):
            w.setEnabled(False)
        self.proc.start("ffmpeg", args)

    def failed(self, code):
        if code == QProcess.FailedToStart:
            self.error = "FFmpeg is unavailable."
            self.complete(1)

    def read_error(self):
        self.error = (self.error + bytes(self.proc.readAllStandardError()).decode(errors="replace"))[
            -400:
        ]

    def progress(self):
        while self.proc.canReadLine():
            key, _, value = bytes(self.proc.readLine()).partition(b"=")
            if key == b"out_time_us" and value.strip().isdigit() and self.length > 0:
                self.bar.setValue(min(99, int(int(value) / 10000 / self.length)))

    def complete(self, code, *_):
        self.busy = False
        self.close_btn.setText("Close")
        for w in (self.start, self.end, self.preset, self.save):
            w.setEnabled(True)
        if not code and self.dest.is_file() and self.dest.stat().st_size:
            self.outputs.append(str(self.dest))
            self.bar.setValue(100)
            self.notice.setText("Saved " + self.dest.name)
        elif self.cancelled:
            self.notice.setText("Stopped. An incomplete file may remain in the destination.")
        else:
            self.notice.setText(
                self.error.strip() or "No output. Check the selected streams and time range."
            )

    def reject(self):
        if self.busy:
            self.cancelled = True
            self.proc.kill()
            return
        if self.probe.state() != QProcess.NotRunning:
            self.probe.kill()
            self.probe.waitForFinished(1000)
        super().reject()


class Library(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(15)
        row(
            layout,
            label("Media library", "title"),
            None,
            button("Open local file", self.open_local, "folder"),
        )
        self.search = field("Find a file by name or folder")
        self.types = Combo(["All files", "Video", "Audio", "Other", "Missing"])
        self.types.setAccessibleName("Filter library")
        row(layout, (self.search, 2), (self.types, 1), button("Refresh", self.refresh, "history"))
        self.summary = label("", "muted")
        layout.addWidget(self.summary)
        self.table = table(["File", "Type", "Size", "Added"])
        layout.addWidget(self.table, 1)
        self.location = label("", "caption")
        self.location.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.location.setWordWrap(True)
        layout.addWidget(self.location)
        self.open = button("Open folder", self.reveal, "folder")
        self.play = button("Play", self.play_file, "play")
        self.convert = button("Media tools", self.tools, "tune", "primary", INK)
        row(layout, self.open, None, self.play, self.convert)
        self.table.itemSelectionChanged.connect(self.select)
        self.search.textChanged.connect(self.filter)
        self.types.currentIndexChanged.connect(self.filter)
        self.records = []

    def refresh(self):
        seen = set()
        self.records = []
        for r in self.host.store.history():
            for name in json.loads(r["files"]):
                path = Path(name)
                if path in seen:
                    continue
                seen.add(path)
                ext = path.suffix.lower()
                kind = "Audio" if ext in AUDIO else "Video" if ext in VIDEO else "Other"
                try:
                    size = path.stat().st_size
                except OSError:
                    size = None
                    kind = "Missing"
                self.records.append((path, kind, size, r["created"]))
        self.filter()

    def filter(self):
        self.table.setRowCount(0)
        self.shown = []
        total = 0
        for path, kind, size, created in self.records:
            if self.types.currentIndex() and kind != self.types.currentText():
                continue
            if self.search.text().lower() not in str(path).lower():
                continue
            self.shown.append(path)
            insert(self.table, [path.name, kind, size_text(size) if size is not None else "—", created])
            total += size or 0
        self.summary.setText(
            f"{len(self.shown)} files    ·    {size_text(total) if total else '0 B'} on disk"
        )
        self.table.selectRow(0)
        self.select()

    def select(self):
        i = self.table.currentRow()
        self.path = self.shown[i] if i >= 0 else None
        self.location.setText(
            str(self.path) if self.path else "Recorded downloads and local exports appear here."
        )
        self.open.setEnabled(bool(self.path and self.path.parent.is_dir()))
        usable = bool(self.path and self.path.is_file() and self.path.suffix.lower() in AUDIO | VIDEO)
        self.convert.setEnabled(usable)
        self.play.setEnabled(usable)

    def reveal(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path.parent))):
            self.host.warn("Unable to open the folder.")

    def play_file(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path))):
            self.host.warn("Unable to open the media player.")

    def open_local(self):
        name = QFileDialog.getOpenFileName(self, "Choose local media")[0]
        if name:
            self.tools(path=Path(name))

    def tools(self, checked=False, path=None):
        if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
            self.host.warn("Media tools require FFmpeg and FFprobe.")
            return
        d = MediaTools(self, path or self.path)
        d.exec()
        for filename in d.outputs:
            self.host.store.export(filename)
        if d.outputs:
            self.refresh()
        d.deleteLater()
