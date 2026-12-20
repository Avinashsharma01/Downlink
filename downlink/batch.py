"""Plan separate per-source and per-profile jobs without changing the draft."""

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDateTimeEdit,
    QDialog,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from .model import Job
from .style import INK, Combo, box, button, confirm, label, row


def safe_caption(source):
    try:
        u = urlsplit(source)
        if u.hostname:
            leaf = Path(u.path).name
            return u.hostname + ("/" + leaf[:38] if leaf and not u.query else "/…" if u.path else "")
    except ValueError:
        pass
    return "Source"


def make_jobs(sources, targets, organize, stamp):
    jobs = []
    for number, source in sources:
        for slot, job in enumerate(targets, 1):
            if (
                job.binary
                or job.needs_input
                or job.keys
                & {"--batch-file", "--load-info-json", "--update", "--update-to", "--rm-cache-dir"}
            ):
                raise ValueError(
                    "Use the main download screen for file input, binary output or maintenance commands."
                )
            if organize and (job.keys & {"--output", "--paths"} or job.native):
                raise ValueError(
                    "Remove output overrides or turn off separate folders to keep existing paths."
                )
            folder = Path(job.folder)
            if organize:
                folder = folder / f"Batch {stamp}" / f"{number:03} - {slot:02} {job.mode}"
            single = replace(job, sources=[source], folder=str(folder), extra=[r[:] for r in job.extra])
            single.validate()
            jobs.append(single)
    return jobs


def known_sources(window):
    known = {s: "In queue" for k in window.pending for s in window.sessions[k].sources}
    for entry in window.store.history():
        if entry["status"] not in ("Warnings", "Completed") or not json.loads(entry["files"]):
            continue
        session = window.sessions.get(entry["id"])
        sources = (
            session.sources if session else (json.loads(entry["snapshot"]) or {}).get("sources", [])
        )
        if len(sources) == 1:
            known.setdefault(sources[0], "In history")
    return known


class Planner(QDialog):
    def __init__(self, home):
        super().__init__(home)
        self.setWindowTitle("Batch planner")
        self.resize(910, 665)
        self.window = home.window
        self.jobs = []
        self.when = 0
        self.stamp = datetime.now().strftime("%Y-%m-%d %H%M%S-%f")[:-3]
        self.draft = home.job()
        self.targets = [
            self.draft,
            Job([], self.draft.folder, mode="Audio", container="MP3", playlist=self.draft.playlist),
            Job(
                [],
                self.draft.folder,
                mode="Metadata",
                quality="Info JSON",
                container="Video only",
                playlist=self.draft.playlist,
            ),
        ]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(label("Batch planner", "title"))
        layout.addWidget(
            label(
                "Each selected link runs once per output. Presets and profiles use their own settings.",
                "muted",
            )
        )
        a, left = box(gap=9)
        b, right = box(gap=9)
        row(
            left,
            label("Sources", "section"),
            None,
            button("All", lambda: self.select(True), role="flat"),
            button("New only", lambda: self.select(False), role="flat"),
        )
        self.sources = QListWidget()
        self.sources.setAccessibleName("Choose batch links")
        self.outputs = QListWidget()
        self.outputs.setAccessibleName("Choose batch outputs")
        self.sources.setSelectionMode(QAbstractItemView.NoSelection)
        self.outputs.setSelectionMode(QAbstractItemView.NoSelection)
        known = known_sources(self.window)
        seen = set()
        for i, source in enumerate(self.draft.sources, 1):
            tag = "Repeated" if source in seen else known.get(source, "")
            seen.add(source)
            item = self.add(
                self.sources,
                f"{i:02}    {safe_caption(source)}" + (f"    ·    {tag}" if tag else ""),
                not tag,
            )
            item.setData(Qt.UserRole, tag)
        left.addWidget(self.sources)
        row(
            right,
            label("Outputs", "section"),
            None,
            label("Additional presets ignore draft flags", "caption"),
        )
        self.add(self.outputs, "Current settings  ·  " + self.draft.mode, True)
        self.add(self.outputs, "MP3 audio  ·  Best quality")
        self.add(self.outputs, "Metadata  ·  Info JSON")
        for name, data in self.window.store.profiles().items():
            self.targets.append(Job(**data))
            self.add(self.outputs, f"{name}  ·  {data['mode']}")
        for i, job in enumerate(self.targets):
            self.outputs.item(i).setToolTip(job.folder + "\n" + ", ".join(r[0] for r in job.extra))
        right.addWidget(self.outputs)
        h = row(layout, (a, 1), (b, 1), gap=18)
        layout.setStretchFactor(h, 1)
        self.organize = QCheckBox("Separate folders for parallel downloads")
        self.organize.setChecked(
            not bool(self.draft.keys & {"--output", "--paths"} or self.draft.native)
        )
        self.path = label("", "caption")
        self.path.setWordWrap(True)
        layout.addWidget(self.organize)
        layout.addWidget(self.path)
        panel, form = box(margin=14, role="card")
        self.delay = QCheckBox("Start at")
        self.date = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self.date.setDisplayFormat("dd MMM yyyy   HH:mm")
        self.date.setCalendarPopup(True)
        self.date.setEnabled(False)
        self.delay.toggled.connect(self.date.setEnabled)
        self.retry = Combo(["No retries", "1 retry", "2 retries", "3 retries"])
        self.retry.setAccessibleName("Extra attempts for failed jobs")
        self.retry.setMaximumWidth(160)
        row(form, self.delay, self.date, None, label("On failure", "muted"), self.retry)
        tip = label(
            "Keep Downlink open for scheduled jobs. Eligible failures retry after 10 seconds.", "caption"
        )
        tip.setWordWrap(True)
        form.addWidget(tip)
        layout.addWidget(panel)
        self.summary = label("", "success")
        self.start = button("Add to queue", self.submit, "queue", "primary", INK)
        row(layout, self.summary, None, button("Cancel", self.reject), self.start)
        self.sources.itemChanged.connect(self.update_plan)
        self.outputs.itemChanged.connect(self.update_plan)
        self.organize.toggled.connect(self.update_plan)
        self.update_plan()

    @staticmethod
    def add(lst, title, checked=False):
        item = QListWidgetItem(title)
        item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        lst.addItem(item)
        return item

    def select(self, all_items):
        self.sources.blockSignals(True)
        for i in range(self.sources.count()):
            item = self.sources.item(i)
            item.setCheckState(Qt.Checked if all_items or not item.data(Qt.UserRole) else Qt.Unchecked)
        self.sources.blockSignals(False)
        self.update_plan()

    def update_plan(self):
        self.selected = [
            (i + 1, s)
            for i, s in enumerate(self.draft.sources)
            if self.sources.item(i).checkState() == Qt.Checked
        ]
        self.chosen = [
            j for i, j in enumerate(self.targets) if self.outputs.item(i).checkState() == Qt.Checked
        ]
        count = len(self.selected) * len(self.chosen)
        self.summary.setText(
            f"{len(self.selected)} links   ×   {len(self.chosen)} outputs   =   {count} jobs"
        )
        self.start.setEnabled(bool(count))
        self.path.setText(
            f"Each destination gets a Batch {self.stamp} folder with one subfolder per job."
            if self.organize.isChecked()
            else "Use original destinations. Jobs sharing a folder will run one at a time."
        )

    def submit(self):
        if self.delay.isChecked():
            if self.date.dateTime() <= QDateTime.currentDateTime():
                self.window.warn("Choose a future local time.")
                return
            self.when = self.date.dateTime().toSecsSinceEpoch()
        else:
            self.when = 0
        try:
            self.jobs = make_jobs(self.selected, self.chosen, self.organize.isChecked(), self.stamp)
        except ValueError as exc:
            self.window.warn(str(exc))
            return
        flags = sorted({f for j in self.chosen for f in j.review})
        if flags and not confirm(
            self,
            "Review batch settings",
            f"These settings may execute programs, change files or access private data across {len(self.jobs)} jobs. Continue only if you trust them.\n\n"
            + "\n".join(flags),
        ):
            return
        self.accept()
