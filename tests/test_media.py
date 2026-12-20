"""End-to-end tests using only generated media on a loopback HTTP server."""

import functools
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from downlink.engine import Runner
from downlink.model import Job
from downlink.window import Window

APP = QApplication.instance() or QApplication([])


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, *args):
        try:
            super().copyfile(*args)
        except (ConnectionResetError, BrokenPipeError):
            pass


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.src = Path(cls.dir.name) / "fixture.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=320x240:r=24",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440",
                "-t",
                "3",
                "-c:v",
                "mpeg4",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(cls.src),
            ],
            check=True,
        )
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(Handler, directory=cls.dir.name)
        )
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/fixture.mp4"

    def setUp(self):
        self.out = Path(self.dir.name) / ("space & 音 " + self._testMethodName)
        self.job = Job([self.url], str(self.out))

    def execute(self, inspect=False, cancel=False):
        r = Runner(self.job, inspect)
        self.events = []
        self.logs = []
        self.files = []
        self.info = []
        self.results = []
        loop = QEventLoop()
        self.questions = []

        def respond(text, secret):
            self.questions.append((text, secret))
            r.reply("" if not secret else "test")

        r.prompt.connect(respond)
        r.metadata.connect(self.info.append)
        r.progress.connect(lambda p, t: self.events.append(p))
        r.message.connect(self.logs.append)
        r.artifact.connect(self.files.append)
        r.done.connect(self.results.append)
        r.done.connect(loop.quit)
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(r.cancel)
        timer.start(20000)
        if cancel:
            r.progress.connect(lambda *_: r.cancel() if not r.cancelled else None)
        r.start()
        loop.exec()
        timer.stop()
        return self.results[0]

    def streams(self):
        return {
            s["codec_type"]
            for s in json.loads(
                subprocess.check_output(
                    ["ffprobe", "-loglevel", "error", "-show_streams", "-of", "json", self.files[0]]
                )
            )["streams"]
        }

    def test_inspection_and_simulation(self):
        self.assertEqual(self.execute(True), "Completed")
        self.assertTrue(self.info[0]["formats"])
        self.assertFalse(self.out.exists())
        self.job.simulate = True
        self.assertEqual(self.execute(), "Simulated")
        self.assertFalse(list(self.out.iterdir()))

    def test_video(self):
        self.assertEqual(self.execute(), "Completed")
        self.assertEqual(self.streams(), {"video", "audio"})
        self.assertIn(100, self.events)

    def test_audio(self):
        self.job.mode = "Audio"
        self.job.container = "MP3"
        self.assertEqual(self.execute(), "Completed")
        self.assertEqual(self.streams(), {"audio"})
        self.assertTrue(self.files[0].endswith(".mp3"))

    def test_metadata(self):
        self.job.mode = "Metadata"
        self.job.quality = "Info JSON"
        self.job.container = "Video only"
        self.execute()
        self.assertTrue(list(self.out.glob("*.info.json")))
        self.assertFalse(list(self.out.glob("*.mp4")))

    def test_cancel_and_retry(self):
        self.job.extra = [["--limit-rate", "40K"]]
        self.assertEqual(self.execute(cancel=True), "Cancelled")
        self.job.extra = []
        self.assertEqual(self.execute(), "Completed")
        self.assertEqual(Path(self.files[0]).read_bytes(), self.src.read_bytes())

    def test_click_download(self):
        w = Window(Path(self.dir.name) / "library.sqlite")
        w.show()
        w.home.load(self.job)
        w.home.runbtn.click()
        self.assertEqual(w.pages.currentIndex(), 1)
        loop = QEventLoop()
        w.running.done.connect(loop.quit)
        QTimer.singleShot(20000, loop, loop.quit)
        loop.exec()
        self.assertFalse(w.pending)
        w.show_page(2)
        self.assertEqual(w.selected()["status"], "Completed")
        w.restore()
        self.assertEqual(w.home.job(), self.job)
        w.close()

    def test_binary_stdout(self):
        self.job.mode = "CLI"
        self.job.stdout_file = str(self.out / "bytes.mp4")
        self.job.extra = [["-o", "-"]]
        self.assertEqual(self.execute(), "Completed")
        self.assertEqual(Path(self.files[0]).read_bytes(), self.src.read_bytes())
        with self.assertRaises(ValueError):
            self.job.validate()

    def test_format_prompt(self):
        self.job.extra = [["--format", "-"]]
        self.assertEqual(self.execute(), "Completed")
        self.assertEqual(len(self.questions), 1)
        self.assertFalse(self.questions[0][1])

    def test_stdin_batch(self):
        src = Path(self.dir.name) / "urls.txt"
        src.write_text(self.url + "\n")
        self.job.sources = []
        self.job.extra = [["-a", "-"]]
        self.job.stdin_file = str(src)
        self.assertEqual(self.execute(), "Completed")
        self.assertTrue(list(self.out.glob("*.mp4")))

    def test_missing_source(self):
        self.job.sources = [self.url + "/missing?token=never-display-this"]
        self.assertEqual(self.execute(), "Failed")
        self.assertNotIn("never-display-this", " ".join(self.logs))

    def test_subtitle_only(self):
        subs = Path(self.dir.name) / "captions.vtt"
        subs.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nTesting\n\n")
        info = Path(self.dir.name) / "sample.info.json"
        info.write_text(
            json.dumps(
                {
                    "id": "fixture",
                    "title": "Fixture",
                    "extractor": "generic",
                    "extractor_key": "Generic",
                    "webpage_url": self.url,
                    "url": self.url,
                    "ext": "mp4",
                    "subtitles": {
                        "en": [{"url": self.url.replace("fixture.mp4", "captions.vtt"), "ext": "vtt"}]
                    },
                }
            )
        )
        self.job.sources = []
        self.job.extra = [["--load-info-json", str(info)]]
        self.job.mode = "Subtitles"
        self.job.quality = "English"
        self.job.container = "SRT"
        self.assertEqual(self.execute(), "Completed")
        self.assertTrue(list(self.out.glob("*.srt")))
        self.assertFalse(list(self.out.glob("*.mp4")))

    def test_clip_from_studio(self):
        from downlink.studio import Inspect

        d = Inspect(None, self.job, False)
        d.metadata(
            {
                "title": "Fixture",
                "duration": 3,
                "chapters": [{"title": "Part", "start_time": 0.5, "end_time": 2.0}],
            }
        )
        d.tabs.setCurrentIndex(1)
        d.select_chapter(1)
        d.precise.setChecked(True)
        d.apply()
        self.job.extra = d.changes
        self.assertEqual(self.execute(), "Completed", self.logs)
        length = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                self.files[0],
            ]
        )
        self.assertAlmostEqual(float(length), 1.5, delta=0.15)

    def test_parallel_independent_downloads(self):
        from downlink.batch import make_jobs

        w = Window(Path(self.dir.name) / "parallel.sqlite")
        jobs = make_jobs(
            [(1, self.url)],
            [self.job, Job([], str(self.out), mode="Audio", container="MP3")],
            True,
            "test",
        )
        w.enqueue_many(jobs)
        self.assertEqual(len(w.workers), 2)
        loop = QEventLoop()
        for worker in w.workers.values():
            worker.done.connect(lambda *_: loop.quit() if not w.pending else None)
        QTimer.singleShot(20000, loop, loop.quit)
        loop.exec()
        self.assertFalse(w.pending)
        self.assertEqual([r["status"] for r in w.store.history()], ["Completed", "Completed"])
        self.assertEqual({Path(fs[0]).suffix for fs in w.files.values()}, {".mp4", ".mp3"})
        w.close()

    def test_studio_inspect_and_choose(self):
        from downlink.studio import Inspect

        d = Inspect(None, self.job)
        loop = QEventLoop()
        d.runner.done.connect(loop.quit)
        QTimer.singleShot(15000, loop, loop.quit)
        loop.exec()
        self.assertTrue(d.table.rowCount())
        d.apply()
        self.assertEqual(d.changes[0][0], "--format")
        self.job.extra = d.changes
        self.assertEqual(self.execute(), "Completed", self.logs)

    def test_local_media_tools(self):
        from downlink.library import OUTPUTS, MediaTools

        self.out.mkdir()
        d = MediaTools(None, self.src)

        def wait_for(process):
            loop = QEventLoop()
            process.finished.connect(loop.quit)
            QTimer.singleShot(15000, loop, loop.quit)
            loop.exec()

        wait_for(d.probe)
        self.assertTrue(d.save.isEnabled(), d.info.toPlainText())
        self.assertAlmostEqual(d.duration, 3, delta=0.2)
        self.assertIn("320 × 240", d.info.toPlainText())
        d.start.setText("0.5")
        d.end.setText("2.0")
        for i, (_, (suffix, _args)) in enumerate(OUTPUTS.items()):
            with self.subTest(suffix=suffix, index=i):
                d.preset.setCurrentIndex(i)
                dest = self.out / f"output{i}{suffix}"
                d.export(dest)
                wait_for(d.proc)
                self.assertIn(str(dest), d.outputs, d.notice.text())
                self.assertGreater(dest.stat().st_size, 0)
                d.export(dest)
                self.assertFalse(d.busy)
                self.assertIn("protected", d.notice.text())
        d.close()

    def test_concurrent_cancel_and_collision(self):
        from dataclasses import replace

        w = Window(self.out / "db")
        slow = replace(self.job, folder=str(self.out / "first"), extra=[["-r", "10K"]])
        w.enqueue_many([slow, self.job, replace(self.job, folder=str(self.out / "second"))])
        self.assertEqual(set(w.workers), {1, 3})
        w.qtable.selectRow(0)
        w.cancel()
        loop = QEventLoop()
        timer = QTimer()
        timer.timeout.connect(lambda: loop.quit() if not w.pending else None)
        timer.start(20)
        QTimer.singleShot(20000, loop, loop.quit)
        loop.exec()
        timer.stop()
        self.assertFalse(w.pending)
        self.assertEqual(
            [r["status"] for r in w.store.history()], ["Completed", "Completed", "Cancelled"]
        )
        w.show_page(5)
        self.assertEqual(len(w.library.shown), 2)
        w.close()

    def test_watch_archive(self):
        w = Window(self.out / "store.sqlite")
        watch = w.watchlist
        w.store.save_feed(
            {
                "id": "fixture",
                "url": self.url,
                "folder": str(self.out / "watched"),
                "limit": 5,
                "name": "Fixture",
                "period": "Manual only",
                "format": "Best available",
                "last": "Not checked",
                "due": 0,
            }
        )
        watch.refresh()
        for expected in ["1 saved", "No new files"]:
            watch.check_now()
            self.assertIsNotNone(w.running)
            loop = QEventLoop()
            w.running.done.connect(loop.quit)
            QTimer.singleShot(20000, loop, loop.quit)
            loop.exec()
            self.assertEqual(watch.current()["last"], expected, w.log.toPlainText())
            self.assertFalse(watch.active)
        self.assertEqual(len(list((self.out / "watched").glob("*.mp4"))), 1)
        w.close()
