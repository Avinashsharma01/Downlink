import json
import os
import shlex
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from downlink.catalog import GROUPS, INDEX, OPTIONS, differences, manifest, parse_config
from downlink.editor import Editor, OptionDialog
from downlink.model import MODES, Job, scrub
from downlink.storage import Store
from downlink.window import Window

APP = QApplication.instance() or QApplication([])


class Catalog(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(
            Counter(o.status for o in OPTIONS), {"public": 250, "hidden": 42, "deprecated": 31}
        )
        self.assertEqual(len(INDEX), 394)
        self.assertEqual(len(GROUPS) - 1, 16)
        old = manifest()
        new = json.loads(json.dumps(old))
        new["--format"]["count"] = 3
        new["--future"] = {}
        self.assertEqual(differences(old, new), {"--future", "--format"})

    def test_every_option_round_trip(self):
        # This checks arity, token boundaries and UI persistence, not all runtime effects.
        for flag, opt in INDEX.items():
            with self.subTest(flag=flag):
                value = opt.choices[0] if opt.choices else "7" if opt.kind in ("int", "float") else "a b"
                row = [flag, *([value] * opt.count)]
                self.assertEqual(parse_config(shlex.join(row)), [row])
                job = Job(["-private"], "/tmp", mode="CLI", extra=[row])
                self.assertEqual(job.argv()[2:], [*row, "--", "-private"])
                dlg = OptionDialog(None, opt, row)
                dlg.save()
                self.assertEqual(dlg.result_row, row)
                dlg.deleteLater()

    def test_config(self):
        rows = parse_config(
            "-o '%(title)s [%(id)s].%(ext)s' -S size --format-sort-reset -S 'res:720' --replace-in-metadata title 'A B' '' --no-playlist # ok"
        )
        self.assertEqual(parse_config("\n".join(map(shlex.join, rows))), rows)
        for text in (
            "--unknown",
            "-o",
            "--alias a",
            "--max-downloads abc",
            "--no-playlist=arg",
        ):
            with self.assertRaises(ValueError):
                parse_config(text)

    def test_private(self):
        job = Job(
            ["https://site.invalid/url?key=private1"],
            "/tmp",
            extra=[["-p", "private2"], ["--add-headers", "Cookie: private3"]],
        )
        self.assertIsNone(job.snapshot())
        self.assertNotIn("private1", job.preview())
        self.assertNotIn("private2", job.preview())
        self.assertNotIn("private3", job.preview())
        self.assertNotIn("private2", scrub("value private2", job))
        with self.assertRaises(ValueError):
            job.profile()

    def test_inspect_isolation(self):
        job = Job(
            ["https://invalid.test"],
            "/tmp",
            extra=[
                ["--exec", "test"],
                ["--mark-watched"],
                ["--rm-cache-dir"],
                ["--config-locations", "config"],
                ["--plugin-dirs", "dir"],
            ],
            native=True,
            plugins=True,
        )
        args = job.argv(inspect=True)
        self.assertIn("--ignore-config", args)
        self.assertIn("--no-plugin-dirs", args)
        self.assertFalse(set(args) & job.keys)

    def test_switch_views_and_queue(self):
        with tempfile.TemporaryDirectory() as root:
            w = Window(Path(root) / "db")
            job = Job(
                ["https://a.test/video"],
                root,
                extra=[["--format-sort", "size"], ["--format-sort-reset"], ["--format-sort", "res:720"]],
            )
            w.home.load(job)
            for mode in MODES:
                w.home.select(mode)
                w.home.job().validate()
                self.assertEqual(w.home.job().extra, job.extra)
            dlg = Editor(w, job)
            dlg.search.setText("--srt-langs")
            self.assertEqual(dlg.available.count(), 1)
            dlg.active.setCurrentRow(0)
            dlg.move(1)
            self.assertEqual(dlg.rows[0], job.extra[1])
            dlg.close()
            w.toggle()
            w.enqueue(job)
            w.enqueue(job)
            w.qtable.selectRow(0)
            w.move(1)
            self.assertEqual(w.pending, [2, 1])
            w.cancel()
            w.cancel()
            w.close()

    def test_storage_restart(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "db"
            db = Store(path)
            job = Job(["https://test.invalid/video"], root)
            db.enqueue(job)
            db.save("My preset", job)
            db.db.close()
            db = Store(path)
            self.assertEqual(db.history()[0]["status"], "Interrupted")
            self.assertEqual(Job(**json.loads(db.history()[0]["snapshot"])), job)
            self.assertEqual(db.profiles()["My preset"]["sources"], [])
            db.db.close()

    def test_custom_controls_preserve_order(self):
        from downlink.editor import Customize

        rows = [["-o", "simple"], ["-S", "size"], ["-S", "res:720"], ["--write-subs"]]
        d = Customize(None, rows)
        d.controls["--output"][0].setText("new")
        d.controls["--write-subs"][0].setChecked(False)
        d.controls["--embed-subs"][0].setChecked(True)
        d.save()
        self.assertEqual(d.rows, [["-o", "new"], *rows[1:3], ["--embed-subs"]])
        self.assertEqual(rows[0][1], "simple")

    def test_entrypoint(self):
        import subprocess
        import sys

        script = """
from downlink.__main__ import main,Window
from PySide6.QtCore import QTimer
show=Window.show
def briefly(window):
    show(window)
    QTimer.singleShot(100,window.close)
Window.show=briefly
raise SystemExit(main())
"""
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                [sys.executable, "-c", script],
                env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "XDG_DATA_HOME": folder},
                timeout=10,
                check=True,
            )
            self.assertTrue((Path(folder) / "Downlink" / "library.sqlite").exists())
