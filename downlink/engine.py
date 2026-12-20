"""Asynchronous, shell-free execution of the selected Python installation's yt-dlp."""

import json
import os
import re
import secrets
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from .model import Job, environment, scrub

# Transfer the argument vector via a pipe so private options stay out of ps output.
WORKER = str(Path(__file__).with_name("worker.py"))
PROGRESS = re.compile(r"DL_PROGRESS\s+(\S+)\s+(.+?)\s+(\S+)")


class Runner(QObject):
    progress = Signal(int, str)
    message = Signal(str)
    artifact = Signal(str)
    metadata = Signal(dict)
    done = Signal(str)
    prompt = Signal(str, bool)

    def __init__(self, job: Job, inspect=False, parent=None):
        super().__init__(parent)
        self.job = job
        self.marker = "DL_INPUT_" + secrets.token_hex(16)
        self.inspect = inspect
        self.cancelled = False
        self.warned = False
        self.finished = False
        self.found = 0
        self.buffers = [bytearray(), bytearray()]
        self.process = p = QProcess(self)
        if os.name == "posix":
            p.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        env = QProcessEnvironment()
        for k, v in environment(job, inspect).items():
            env.insert(k, v)
        p.setProcessEnvironment(env)
        p.readyReadStandardOutput.connect(lambda: self.read(0))
        p.readyReadStandardError.connect(lambda: self.read(1))
        p.started.connect(self.started)
        p.finished.connect(self.finish)
        p.errorOccurred.connect(self.error)

    def start(self):
        self.job.validate(self.inspect)
        if not self.inspect:
            path = Path(self.job.folder)
            path.mkdir(parents=True, exist_ok=True)
            self.process.setWorkingDirectory(str(path))
        self.process.start(sys.executable, ["-I", "-u", WORKER])

    def started(self):
        if self.cancelled:
            self.stop(True)
            return
        interactive = not self.inspect and not self.job.stdin_file
        message = {
            "args": self.job.argv(self.inspect),
            "marker": self.marker,
            "interactive": interactive,
            "output": self.job.stdout_file if not self.inspect else "",
        }
        self.process.write(json.dumps(message).encode() + b"\n")
        if not interactive:
            if not self.inspect and self.job.stdin_file:
                try:
                    data = Path(self.job.stdin_file).read_bytes()
                except OSError as exc:
                    self.message.emit(str(exc))
                    self.cancel()
                    return
                self.process.write(data)
            self.process.closeWriteChannel()

    def reply(self, value):
        self.process.write(json.dumps(value).encode() + b"\n")

    def error(self, code):
        if code == QProcess.ProcessError.FailedToStart:
            self.message.emit(self.process.errorString())
            self.finish(1)

    def read(self, channel, flush=False):
        data = (self.process.readAllStandardError if channel else self.process.readAllStandardOutput)()
        buf = self.buffers[channel]
        buf.extend(bytes(data))
        if flush and buf:
            buf.extend(b"\n")
        while (i := buf.find(b"\n")) >= 0:
            line = buf[:i].decode("utf8", "replace").strip()
            del buf[: i + 1]
            if line:
                self.handle(line, channel)
        if len(buf) > 32 * 1024 * 1024:
            self.message.emit("A single output record exceeded 32 MiB.")
            self.cancel()

    def handle(self, line, channel):
        if channel and line.startswith(self.marker):
            text, secret = json.loads(line[len(self.marker) :])
            self.prompt.emit(text, secret)
            return
        if self.inspect and not channel:
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    self.found += 1
                    self.metadata.emit(item)
            except ValueError:
                self.warned = True
            return
        if self.job.managed and not self.inspect:
            if m := PROGRESS.fullmatch(line):
                percent, speed, eta = m.groups()
                self.progress.emit(
                    int(float(percent[:-1])) if re.fullmatch(r"[0-9.]+%", percent) else -1,
                    f"{speed}    ETA {eta}",
                )
                return
            if not channel and line.startswith("DL_FILE "):
                try:
                    path = json.loads(line[8:])
                    if isinstance(path, str) and not Path(path).is_absolute():
                        path = str(Path(self.job.folder) / path)
                    if isinstance(path, str) and Path(path).is_file():
                        self.found += 1
                        self.artifact.emit(path)
                        self.message.emit("Saved  " + Path(path).name)
                        return
                except (ValueError, OSError):
                    pass
        if line.startswith(("WARNING:", "ERROR:")):
            self.warned = True
        if "--print-traffic" in self.job.keys or "--dump-pages" in self.job.keys:
            self.message.emit("[Sensitive diagnostic output hidden]")
        else:
            self.message.emit(scrub(line[:8000], self.job))

    def finish(self, code, *_):
        if self.finished:
            return
        self.read(0, True)
        self.read(1, True)
        self.finished = True
        if (
            not self.inspect
            and not code
            and self.job.stdout_file
            and Path(self.job.stdout_file).is_file()
        ):
            self.artifact.emit(self.job.stdout_file)
            self.found += 1
        if self.cancelled:
            status = "Cancelled"
        elif self.inspect and code == 101 and self.found:
            status = "Preview limit reached"
        elif code:
            status = "Partial" if self.found else "Failed"
        elif self.warned:
            status = "Warnings"
        elif self.inspect and not self.found:
            status = "No results"
        elif self.job.simulate:
            status = "Simulated"
        elif (
            self.job.managed
            and not self.found
            and (self.job.mode in ("Metadata", "Subtitles") or "--skip-download" in self.job.keys)
        ):
            status = "Finished · sidecars"
        elif self.job.managed and not self.found:
            status = "Finished · no media"
        else:
            status = "Completed"
        self.done.emit(status)

    def stop(self, force):
        pid = self.process.processId()
        if not pid:
            return
        if os.name == "posix":
            try:
                os.killpg(pid, signal.SIGKILL if force else signal.SIGINT)
            except ProcessLookupError:
                pass
        elif force:
            self.process.kill()
        else:
            self.process.terminate()

    def cancel(self):
        self.cancelled = True
        self.stop(False)
        QTimer.singleShot(2500, self, lambda: self.stop(True))
