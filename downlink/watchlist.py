"""Opt-in feed checks. No scheduled work runs outside the app."""

import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QFileDialog, QVBoxLayout, QWidget

from .home import insert, table
from .model import Job
from .style import INK, Combo, button, confirm, field, label, row

PERIODS = {"Manual only": 0, "Hourly": 3600, "Every 6 hours": 21600, "Daily": 86400, "Weekly": 604800}


def check_source(url):
    try:
        parts = urlsplit(url)
        if (
            parts.scheme in ("http", "https")
            and parts.hostname
            and not (parts.username or parts.password or parts.fragment)
        ):
            if not parts.query:
                return
            fields = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True)
            if fields and all(
                k in ("list", "v", "index") and re.fullmatch("[a-zA-Z0-9_-]+", v) for k, v in fields
            ):
                return
    except ValueError:
        pass
    raise ValueError(
        "Use a public HTTP or HTTPS link. Remove credentials, tracking parameters and private tokens."
    )


def feed_job(feed, root):
    check_source(feed["url"])
    archive = root / "archives" / f"{feed['id']}.txt"
    opts = [
        ["--download-archive", str(archive)],
        ["--playlist-items", f"1:{feed['limit']}"],
        ["--match-filters", "!is_live & !is_upcoming"],
        ["--no-overwrites"],
    ]
    if feed["format"] == "MP3":
        return Job(
            [feed["url"]], feed["folder"], mode="Audio", container="MP3", playlist=True, extra=opts
        )
    return Job([feed["url"]], feed["folder"], quality=feed["format"], playlist=True, extra=opts)


class FeedDialog(QDialog):
    def __init__(self, parent, settings):
        super().__init__(parent)
        self.data = settings.copy()
        self.setMinimumWidth(610)
        self.setWindowTitle("Watchlist settings")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)
        lay.addWidget(label("Watch a channel or playlist", "section"))
        self.title = field("Display name")
        self.title.setText(settings.get("name", ""))
        self.url = field("Public channel or playlist URL")
        self.url.setText(settings.get("url", ""))
        self.url.setReadOnly("id" in settings)
        self.folder = field("Absolute destination folder")
        self.folder.setText(settings["folder"])
        lay.addWidget(self.title)
        lay.addWidget(self.url)
        row(lay, (self.folder, 1), button("Browse", self.browse, "folder"))
        self.fmt = Combo(["Best available", "2160p", "1080p", "720p", "MP3"])
        self.fmt.setCurrentText(settings.get("format", "Best available"))
        self.limit = Combo(["1", "5", "10", "25", "50", "100"])
        self.limit.setCurrentText(str(settings.get("limit", 5)))
        self.every = Combo(list(PERIODS))
        self.every.setCurrentText(settings.get("period", "Manual only"))
        row(
            lay,
            (label("Preferred output", "caption"), 1),
            (label("First entries to check", "caption"), 1),
            (label("Download schedule", "caption"), 1),
        )
        row(lay, (self.fmt, 1), (self.limit, 1), (self.every, 1))
        tip = label(
            "The public URL is saved locally. Scheduled checks download unseen items while Downlink is open, starting at the next interval. The first check can download all selected entries. Changing output settings keeps the archive.",
            "muted",
        )
        tip.setWordWrap(True)
        lay.addWidget(tip)
        self.error = label("", "error")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)
        row(
            lay,
            None,
            button("Cancel", self.reject),
            button("Save watch", self.save, "check", "primary", INK),
        )

    def browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Destination", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def save(self):
        try:
            check_source(self.url.text().strip())
            if not self.title.text().strip():
                raise ValueError("Choose a name.")
            if not Path(self.folder.text()).is_absolute():
                raise ValueError("Select an absolute destination.")
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        period = self.every.currentText()
        self.data.update(
            name=self.title.text().strip(),
            url=self.url.text().strip(),
            folder=self.folder.text(),
            format=self.fmt.currentText(),
            limit=int(self.limit.currentText()),
            period=period,
            due=time.time() + PERIODS[period] if PERIODS[period] else 0,
        )
        self.data.setdefault("id", uuid.uuid4().hex)
        self.data.setdefault("last", "Not checked")
        self.accept()


class Watchlist(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.store = host.store
        self.active = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        row(lay, label("Watchlist", "title"), None, button("Add watch", self.add, "add", "primary", INK))
        tip = label(
            "Save channels and playlists. Check on demand or download unseen entries at a set interval while Downlink is open.",
            "muted",
        )
        tip.setWordWrap(True)
        lay.addWidget(tip)
        self.list = table(["Name", "Output", "Schedule", "Next check", "Last result"])
        lay.addWidget(self.list, 1)
        self.info = label("", "muted")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.remove_btn = button("Remove", self.remove, "close")
        self.edit_btn = button("Settings", self.edit, "tune")
        self.check_btn = button("Check now", self.check_now, "download", "primary", INK)
        row(lay, self.remove_btn, self.edit_btn, None, self.check_btn)
        self.list.itemSelectionChanged.connect(self.selection)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(15000)
        self.refresh()

    def refresh(self, focus=None):
        self.list.blockSignals(True)
        self.list.setRowCount(0)
        self.feeds = self.store.feeds()
        chosen = 0
        for i, f in enumerate(self.feeds):
            if f["id"] == focus:
                chosen = i
            due = datetime.fromtimestamp(f["due"]).strftime("%d %b %H:%M") if f["due"] else "—"
            busy = f["id"] in self.active.values()
            insert(
                self.list, [f["name"], f["format"], f["period"], due, "Queued" if busy else f["last"]]
            )
        self.list.selectRow(chosen)
        self.list.blockSignals(False)
        self.selection()

    def current(self):
        i = self.list.currentRow()
        return self.feeds[i] if i >= 0 else None

    def selection(self):
        f = self.current()
        for b in (self.remove_btn, self.edit_btn, self.check_btn):
            b.setEnabled(bool(f and f["id"] not in self.active.values()))
        self.info.setText(
            f"{f['url']}\nFirst {f['limit']} entries    ·    {f['folder']}"
            if f
            else "Add a public feed to start tracking new items."
        )

    def add(self):
        links = self.host.home.links()
        self.configure(
            {"folder": self.host.home.folder.text(), "url": links[0] if len(links) == 1 else ""}
        )

    def edit(self):
        if f := self.current():
            self.configure(f)

    def configure(self, data):
        dialog = FeedDialog(self, data)
        if dialog.exec():
            self.store.save_feed(dialog.data)
            self.refresh(dialog.data["id"])

    def remove(self):
        f = self.current()
        if f and confirm(
            self,
            "Remove watch",
            "Stop future checks and remove the saved URL? Media and the download archive are kept.",
        ):
            self.store.remove_feed(f["id"])
            self.refresh()

    def tick(self):
        if self.host.closing or self.host.paused:
            return
        for f in list(self.feeds):
            if f["due"] and f["due"] <= time.time() and f["id"] not in self.active.values():
                self.submit(f)

    def check_now(self):
        if f := self.current():
            self.submit(f)

    def submit(self, f):
        if f["id"] in self.active.values():
            return
        delay = PERIODS[f["period"]]
        f["due"] = time.time() + delay if delay else 0
        try:
            job = feed_job(f, self.store.root)
            (self.store.root / "archives").mkdir(parents=True, exist_ok=True, mode=0o700)
            self.host.enqueue_many([job], background=True, watch=f["id"])
        except (OSError, ValueError):
            f["last"] = "Check settings"
        self.store.save_feed(f)
        self.refresh(f["id"])

    def finish(self, key, status, count):
        uid = self.active.pop(key, None)
        if not uid:
            return
        for f in self.feeds:
            if f["id"] == uid:
                f["last"] = (
                    f"{count} saved"
                    if status == "Completed"
                    else ("No new files" if status == "Finished · no media" else status)
                )
                self.store.save_feed(f)
                self.refresh(uid)
                return
