"""Qt queue dispatch with per-job state, folder reservations and bounded retries."""

import time
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QInputDialog, QLineEdit, QPlainTextEdit, QProgressBar

from .engine import Runner
from .home import insert, table
from .style import Combo, box, button, label, row, vector


def exclusive(job):
    # Custom tools, archive files and path overrides can touch arbitrary shared paths.
    return (
        job.mode == "CLI"
        or job.native
        or job.plugins
        or job.binary
        or job.needs_input
        or bool(job.review)
        or bool(
            job.keys
            & {
                "--download-archive",
                "--cache-dir",
                "--print-to-file",
                "--write-pages",
                "--use-postprocessor",
                "--console-title",
                "--user-agent",
                "--load-pages",
            }
        )
    )


def independent(job, other):
    if exclusive(job) or exclusive(other):
        return False
    try:
        left, right = (Path(j.folder).resolve() for j in (job, other))
    except (OSError, RuntimeError):
        return False
    return not (left.is_relative_to(right) or right.is_relative_to(left))


class Queue:
    def queue_page(self):
        self.workers = {}
        self.due = {}
        self.retries = {}
        self.metrics = {}
        self.last_finished = None
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        page, p = box(gap=14)
        self.pause = button("Pause queue", self.toggle, "pause")
        self.parallel = Combo([f"{n} at once" for n in range(1, 7)])
        self.parallel.setAccessibleName("Concurrent jobs")
        self.parallel.setToolTip("Jobs using overlapping destinations or shared files run separately.")
        self.parallel.setMaximumWidth(158)
        self.parallel.setCurrentIndex(int(self.store.get("parallel", "2")) - 1)
        self.parallel.currentIndexChanged.connect(self.set_limit)
        row(p, label("Queue", "title"), None, self.parallel, self.pause)
        self.summary = label("No downloads queued.", "muted")
        p.addWidget(self.summary)
        self.qtable = table(["Source", "Output", "Status", "Progress"])
        self.qtable.setMinimumHeight(164)
        p.addWidget(self.qtable, 3)
        self.stopbtn = button("Cancel", self.cancel, "close")
        self.up = button("Up", lambda: self.move(-1), "up")
        self.down = button("Down", lambda: self.move(1), "down")
        self.startnow = button("Start now", self.start_now, "play")
        row(p, self.up, self.down, None, self.startnow, self.stopbtn)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        p.addWidget(self.progress)
        self.speed = label("Ready", "muted")
        row(p, label("Activity", "section"), None, self.speed)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        p.addWidget(self.log, 2)
        self.qtable.itemSelectionChanged.connect(self.focus_job)
        self.update_buttons()
        return page

    @property
    def running(self):
        return next(iter(self.workers.values()), None)

    def set_limit(self, i):
        self.store.set("parallel", str(i + 1))
        self.next_job()

    def enqueue(self, job):
        self.enqueue_many([job])

    def enqueue_many(self, jobs, due=0, retries=0, *, background=False, watch=None):
        if not jobs:
            return
        for job in jobs:
            job.validate()
        keys = self.store.enqueue_many(jobs)
        for key, job in zip(keys, jobs):
            self.sessions[key] = job
            self.logs[key] = deque(
                maxlen=5000
                if job.keys & {"--list-extractors", "--help", "--extractor-descriptions"}
                else 500
            )
            self.files[key] = []
            self.pending.append(key)
            self.due[key] = due
            self.retries[key] = retries if not exclusive(job) and job.managed else 0
        if watch:
            self.watchlist.active[keys[0]] = watch
        if not background:
            self.show_page(1)
        self.refresh_queue(None if background else keys[0])
        self.next_job()

    def selected_key(self):
        item = self.qtable.item(self.qtable.currentRow(), 0)
        return item.data(Qt.UserRole) if item else None

    def status_text(self, key):
        if key in self.workers:
            return "Stopping" if self.workers[key].cancelled else "Running"
        if self.due[key] > time.time():
            return datetime.fromtimestamp(self.due[key]).strftime("%d %b %H:%M:%S")
        if self.paused:
            return "Paused"
        if any(not independent(self.sessions[key], self.sessions[k]) for k in self.workers):
            return "Waiting for files"
        return "Queued"

    def refresh_queue(self, selected=None):
        selected = selected or self.selected_key()
        self.qtable.blockSignals(True)
        self.qtable.setRowCount(0)
        for i, key in enumerate(self.pending):
            job = self.sessions[key]
            percent, _detail = self.metrics.get(key, (-1, ""))
            insert(
                self.qtable,
                [
                    f"#{key}   {job.title()}",
                    job.mode,
                    self.status_text(key),
                    f"{percent}%" if percent >= 0 else "—",
                ],
            )
            self.qtable.item(i, 0).setData(Qt.UserRole, key)
            self.qtable.item(i, 0).setToolTip(job.folder)
            self.qtable.item(i, 1).setToolTip(f"{job.quality}  ·  {job.container}")
        count = len(self.pending)
        if count:
            self.qtable.selectRow(self.pending.index(selected) if selected in self.pending else 0)
        self.qtable.blockSignals(False)
        self.nav.button(1).setText("  Queue" + (f"    {count}" if count else ""))
        self.status.setText(
            "Paused"
            if self.paused
            else f"{len(self.workers)} running"
            if self.workers
            else "Scheduled"
            if count
            else "Ready"
        )
        delayed = sum(self.due[k] > time.time() for k in self.pending)
        self.summary.setText(
            f"{len(self.workers)} running     ·     {count - len(self.workers) - delayed} waiting     ·     {delayed} scheduled"
            if count
            else "Queue empty. Finished jobs are available in History."
        )
        if delayed and not self.timer.isActive():
            self.timer.start()
        elif not delayed:
            self.timer.stop()
        self.focus_job()

    def focus_job(self):
        self.update_buttons()
        key = self.selected_key() or self.last_finished
        self.log.setPlainText("\n".join(self.logs.get(key, ())))
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        self.show_metric(key)

    def show_metric(self, key):
        value, detail = self.metrics.get(key, (-1, "Waiting" if key else "Ready"))
        self.progress.setRange(0, 0 if value < 0 and key in self.workers else 100)
        self.progress.setValue(max(value, 0))
        self.speed.setText((f"{value}%    " if value >= 0 else "") + detail)

    def update_buttons(self):
        i = self.qtable.currentRow()
        key = self.selected_key()
        self.stopbtn.setEnabled(key is not None)
        self.up.setEnabled(i > len(self.workers))
        self.down.setEnabled(len(self.workers) <= i < len(self.pending) - 1)
        self.startnow.setEnabled(key is not None and self.due[key] > time.time() and not self.paused)

    def start_now(self):
        key = self.selected_key()
        if key is not None:
            self.due[key] = 0
            self.pending.remove(key)
            self.pending.insert(len(self.workers), key)
            self.next_job()

    def move(self, step):
        i = self.qtable.currentRow()
        if min(i, i + step) >= len(self.workers) and max(i, i + step) < len(self.pending):
            self.pending.insert(i + step, self.pending.pop(i))
            self.refresh_queue(self.pending[i + step])

    def toggle(self):
        self.paused = not self.paused
        self.pause.setText("Resume queue" if self.paused else "Pause queue")
        self.pause.setIcon(QIcon(vector("play" if self.paused else "pause")))
        self.next_job()

    def cancel(self):
        key = self.selected_key()
        if key is None:
            return
        if key in self.workers:
            self.workers[key].cancel()
        else:
            self.finish_record(key, "Cancelled")
        self.refresh_queue()

    def tick(self):
        if not self.closing and any(0 < self.due[k] <= time.time() for k in self.pending):
            for k in self.pending:
                if self.due[k] <= time.time():
                    self.due[k] = 0
            self.next_job()

    def next_job(self):
        if self.closing:
            return
        limit = self.parallel.currentIndex() + 1
        for key in list(self.pending):
            if self.paused or len(self.workers) >= limit:
                break
            if key in self.workers or self.due[key] > time.time():
                continue
            if not all(independent(self.sessions[key], self.sessions[k]) for k in self.workers):
                continue
            self.pending.remove(key)
            self.pending.insert(len(self.workers), key)
            self.start_worker(key)
        self.refresh_queue()

    def start_worker(self, key):
        job = self.sessions[key]
        self.workers[key] = worker = Runner(job, parent=self)
        self.store.update(key, "Running", self.files[key])
        self.metrics[key] = (-1, "Starting…")

        def message(line):
            self.logs[key].append(line)
            if self.selected_key() == key:
                self.log.appendPlainText(line)

        worker.message.connect(message)
        worker.artifact.connect(self.files[key].append)
        worker.progress.connect(lambda v, t: self.advance(key, v, t))
        worker.prompt.connect(lambda text, private: self.ask_input(key, text, private))
        worker.done.connect(lambda status: self.complete(key, status))
        try:
            worker.start()
        except (ValueError, OSError) as exc:
            message(str(exc))
            self.complete(key, "Failed")

    def ask_input(self, key, text, private):
        worker = self.workers[key]
        prompt = text if private else (text or "\n".join(self.logs[key])[-350:] or "Enter a response")
        d = QInputDialog(self)
        d.setWindowTitle(f"Job #{key}  ·  yt-dlp requests input")
        d.setLabelText(prompt.replace("<", "‹").replace(">", "›"))
        d.setTextEchoMode(QLineEdit.Password if private else QLineEdit.Normal)
        worker.done.connect(d.reject)
        if d.exec() and key in self.workers:
            worker.reply(d.textValue())
        elif key in self.workers:
            worker.cancel()

    def advance(self, key, value, detail):
        self.metrics[key] = (value, detail)
        if self.selected_key() == key:
            self.show_metric(key)
        i = self.pending.index(key)
        if item := self.qtable.item(i, 3):
            item.setText(f"{value}%" if value >= 0 else "—")

    def finish_record(self, key, status):
        self.pending.remove(key)
        self.last_finished = key
        self.metrics[key] = (100 if status in ("Completed", "Simulated") else 0, status)
        self.store.update(key, status, self.files[key])
        self.logs[key].append(status)
        self.watchlist.finish(key, status, len(self.files[key]))
        self.due.pop(key)
        self.retries.pop(key)

    def complete(self, key, status):
        self.workers.pop(key).deleteLater()
        if status == "Failed" and self.retries[key] and not self.closing:
            self.retries[key] -= 1
            self.pending.remove(key)
            self.pending.append(key)
            self.due[key] = time.time() + 10
            self.metrics[key] = (-1, "Retry scheduled")
            self.logs[key].append("Failed. Retrying in 10 seconds.")
            self.store.update(key, "Queued", self.files[key])
        else:
            self.finish_record(key, status)
        self.refresh_queue()
        if self.pages.currentIndex() == 5:
            self.library.refresh()
        if self.pages.currentIndex() == 2:
            self.refresh_history()
        if self.closing:
            if not self.workers:
                QTimer.singleShot(0, self.close)
        else:
            QTimer.singleShot(0, self, self.next_job)
