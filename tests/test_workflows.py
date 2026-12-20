import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from downlink.batch import Planner, make_jobs
from downlink.model import Job
from downlink.queue import independent
from downlink.studio import Inspect, paired, seconds
from downlink.window import Window

app = QApplication.instance() or QApplication([])


class Workflows(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = directory.name
        self.w = Window(Path(self.root) / "library.sqlite")
        self.addCleanup(self.w.close)
        self.job = Job(["https://demo.invalid/media"], self.root)
        self.w.home.load(self.job)

    def test_user_guide(self):
        self.w.show()
        app.processEvents()
        with patch("downlink.window.QDesktopServices.openUrl", return_value=True) as launch:
            QTest.keyClick(self.w, Qt.Key_F1)
            launch.assert_called_once()
            url = launch.call_args.args[0]
            self.assertEqual(
                url.toString(), "https://github.com/Avinashsharma01/Downlink/blob/main/docs/usage.md"
            )
            self.w.show_page(4)
            launch.return_value = False
            with patch("downlink.window.text_dialog") as fallback:
                guide = next(b for b in self.w.findChildren(QPushButton) if b.text() == "User guide")
                guide.click()
                self.assertEqual(launch.call_count, 2)
                self.assertEqual(fallback.call_args.args[-1], url.toString())
        self.assertEqual(self.w.home.job().sources, self.job.sources)

    def test_batch_duplicate_and_profiles(self):
        self.w.store.save("Custom", self.job)
        self.w.home.sources.appendPlainText(self.job.sources[0] + "\nhttps://demo.invalid/two")
        d = Planner(self.w.home)
        self.assertEqual(len(d.selected), 2)
        self.assertEqual(len(d.targets), 4)
        d.outputs.item(1).setCheckState(Qt.Checked)
        d.submit()
        self.assertEqual(len(d.jobs), 4)
        self.assertEqual(len({j.folder for j in d.jobs}), 4)
        self.assertEqual(d.jobs[1].mode, "Audio")
        self.assertEqual(d.jobs[0].sources, self.job.sources)
        self.assertEqual(self.w.home.job().folder, self.root)

    def test_conflicts(self):
        a, b = make_jobs([(1, "https://a"), (2, "https://b")], [self.job], True, "test")
        self.assertTrue(independent(a, b))
        self.assertFalse(independent(a, self.job))
        b.extra = [["--download-archive", "list.txt"]]
        self.assertFalse(independent(a, b))
        b.extra = [["-o", "direct"]]
        with self.assertRaises(ValueError):
            make_jobs([(1, "test")], [b], True, "now")

    def test_delay_and_retry(self):
        w = self.w
        with patch("downlink.queue.Runner.start"):
            w.enqueue_many([self.job], time.time() + 300, 1)
            self.assertFalse(w.workers)
            w.start_now()
            self.assertTrue(w.running)
            w.running.done.emit("Failed")
            self.assertFalse(w.running)
            self.assertGreater(w.due[1], time.time())
            w.due[1] = time.time() - 1
            w.tick()
            self.assertTrue(w.running)
            w.running.done.emit("Failed")
            self.assertEqual(w.pending, [])
            self.assertEqual(w.store.history()[0]["status"], "Failed")

    def test_stream_size_and_time(self):
        self.assertEqual(
            paired(
                {"format_id": "137", "acodec": "none", "filesize": 100},
                {"format_id": "140", "tbr": 8},
                10,
            ),
            ("137+140", 10100),
        )
        self.assertEqual(seconds("01:01:03.7"), 3663.7)
        for value in ["-2", "1:73", "01:99:90", "abc"]:
            with self.assertRaises(ValueError):
                seconds(value)

    def test_playlist_marks(self):
        d = Inspect(None, self.job, False)
        for idx in [2, 7, 8]:
            d.metadata({"title": f"Item {idx}", "playlist_index": idx})
        self.assertEqual(d.tabs.currentIndex(), 3)
        d.search.setText("Item 7")
        d.mark(True)
        d.apply()
        self.assertEqual(d.changes, [["--yes-playlist"], ["--playlist-items", "7"]])

    def test_studio_combination(self):
        d = Inspect(None, self.job, False)
        d.metadata(
            {
                "title": "Local",
                "id": "source",
                "duration": 3,
                "formats": [
                    {"format_id": "137", "acodec": "none", "vcodec": "h264"},
                    {"format_id": "140", "acodec": "aac", "vcodec": "none"},
                ],
                "subtitles": {"en": []},
            }
        )
        d.kind.setCurrentIndex(2)
        d.apply(keep=True)
        d.tabs.setCurrentIndex(2)
        d.languages.item(0).setCheckState(Qt.Checked)
        d.apply(keep=True)
        d.apply()
        self.assertIn(["--format", "137+140"], d.changes)
        self.assertIn(["--sub-langs", "en"], d.changes)

    def test_missing_library_file(self):
        self.w.store.export(str(Path(self.root) / "no.mp3"))
        self.w.show_page(5)
        self.w.library.types.setCurrentText("Missing")
        self.assertEqual(len(self.w.library.shown), 1)
        self.assertFalse(self.w.library.play.isEnabled())

    def test_feed_privacy_and_timer(self):
        from downlink.watchlist import FeedDialog, check_source

        for url in (
            "file:///private",
            "https://user:secret@test.com",
            "https://site.example/path?token=abc",
        ):
            with self.assertRaises(ValueError):
                check_source(url)
        watch = self.w.watchlist
        d = FeedDialog(watch, {"folder": self.root, "url": "https://example.test/playlist?list=abc_1"})
        d.title.setText("Demo")
        d.every.setCurrentText("Daily")
        d.save()
        self.assertGreater(d.data["due"], time.time())
        d.data["due"] = 1
        self.w.store.save_feed(d.data)
        watch.refresh()
        with patch("downlink.queue.Runner.start"):
            self.w.toggle()
            watch.tick()
            self.assertFalse(watch.active)
            self.w.toggle()
            watch.tick()
            watch.tick()
            self.assertEqual(len(watch.active), 1)
            self.assertEqual(self.w.pages.currentIndex(), 0)
            self.w.running.done.emit("Failed")
            self.assertEqual(watch.current()["last"], "Failed")
            self.assertGreater(watch.current()["due"], time.time())
