"""Render the real UI with example data and no network access."""

import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

from downlink.batch import Planner
from downlink.editor import Customize
from downlink.studio import Inspect
from downlink.style import theme
from downlink.watchlist import FeedDialog
from downlink.window import Window


def capture(widget, name):
    widget.show()
    app.processEvents()
    if not widget.grab().save(f"docs/images/{name}.png"):
        raise OSError(name)


app = QApplication([])
theme(app)
with tempfile.TemporaryDirectory() as tmp:
    w = Window(Path(tmp) / "data.sqlite")
    w.resize(1120, 746)
    w.home.folder.setText("/home/demo/Downloads")
    w.home.sources.setPlainText("https://example.org/film/coast-at-dawn")
    w.home.quality.setCurrentText("1080p")
    w.home.container.setCurrentText("MP4")
    capture(w, "downlink")
    d = Inspect(w.home, w.home.job(), False)
    d.metadata(
        {
            "title": "Coast at Dawn",
            "duration": 278,
            "uploader": "Example Films",
            "subtitles": {"en": [], "es": []},
            "chapters": [
                {"title": "Opening", "start_time": 0, "end_time": 20},
                {"title": "Harbour", "start_time": 20, "end_time": 278},
            ],
            "formats": [
                {
                    "format_id": n,
                    "vcodec": vc,
                    "acodec": ac,
                    "ext": ext,
                    "resolution": res,
                    "language": lang,
                    "fps": fps,
                    "tbr": rate,
                }
                for n, vc, ac, ext, res, lang, fps, rate in [
                    ("139", "none", "aac", "m4a", "audio only", "es", None, 128),
                    ("140", "none", "aac", "m4a", "audio only", "en", None, 192),
                    ("18", "h264", "aac", "mp4", "640×360", "en", 30, 540),
                    ("22", "h264", "aac", "mp4", "1280×720", "en", 30, 1900),
                    ("137", "h264", "none", "mp4", "1920×1080", None, 30, 3500),
                    ("303", "vp9", "none", "webm", "1920×1080", None, 60, 4700),
                    ("401", "av1", "none", "mp4", "3840×2160", None, 60, 13500),
                ]
            ],
        }
    )
    d.state.setText("Completed  ·  1 entry")
    d.cancel.setText("Close")
    d.table.selectRow(2)
    capture(d, "studio")
    d.tabs.setCurrentIndex(1)
    d.sliders[0].setValue(15)
    d.sliders[1].setValue(45)
    d.precise.setChecked(True)
    capture(d, "clip")
    d.close()
    settings = Customize(w.home, [["--output", "%(title)s [%(id)s].%(ext)s"], ["--limit-rate", "2M"]])
    capture(settings, "customize")
    settings.close()
    watch = FeedDialog(
        w.watchlist,
        {
            "name": "Example Films",
            "url": "https://example.org/films",
            "folder": "/home/demo/Downloads/Films",
            "format": "1080p",
            "limit": 1,
        },
    )
    capture(watch, "watch")
    watch.close()
    w.home.sources.appendPlainText(
        "https://example.org/film/field-recordings\nhttps://example.org/film/coast-at-dawn"
    )
    planner = Planner(w.home)
    planner.outputs.item(1).setCheckState(planner.outputs.item(0).checkState())
    capture(planner, "batch")
    planner.close()
    w.close()
