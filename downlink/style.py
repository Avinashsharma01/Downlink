"""Small shared Qt controls and vector artwork."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

MINT = "#69e5bc"
SOFT = "#afbbca"
INK = "#0b2821"
PATHS = {
    "watch": "M4 4a16 16 0 0 1 16 16M4 10a10 10 0 0 1 10 10M7 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "add": "M12 5v14M5 12h14",
    "new": "M12 8v8M8 12h8 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
    "queue": "M4 6h16M4 12h12M4 18h8 M17 16l4 2-4 2z",
    "history": "M3 4v5h5M3 9a9 9 0 1 1 .5 7 M12 7v5l3 2",
    "tune": "M4 7h6m4 0h6M4 17h10m4 0h2 M10 4v6h4V4zM14 14v6h4v-6z",
    "engine": "M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
    "folder": "M3 6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2z M3 10h18",
    "link": "M10 14l4-4 M13 6l2-2a4.24 4.24 0 0 1 6 6l-4 4q-2 2-4 1 M11 18l-2 2a4.24 4.24 0 0 1-6-6l4-4q2-2 4-1",
    "paste": "M9 5H6q-2 0-2 2v12q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-3 M9 3h6v5H9z M9 12h6m-6 4h4",
    "download": "M12 3v12m-5-5 5 5 5-5 M4 15v3q0 2 2 2h12q2 0 2-2v-3",
    "video": "M3 5h18v14H3z M10 9v6l5-3z",
    "audio": "M9 17V6l11-2v11 M9 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0 M20 15a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
    "subtitles": "M3 5h18v14H3z M6 12h4m3 0h5M6 15h7m3 0h2",
    "metadata": "M6 3h8l5 5v13H6z M14 3v6h5 M9 13h7m-7 4h5",
    "cli": "M4 6l6 6-6 6 M13 18h7",
    "search": "M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0",
    "profile": "M6 3h12v18l-6-4-6 4z",
    "down": "M6 9l6 6 6-6",
    "right": "M9 6l6 6-6 6",
    "up": "M6 15l6-6 6 6",
    "close": "M6 6l12 12M18 6 6 18",
    "pause": "M8 5v14M16 5v14",
    "play": "M6 4l14 8-14 8z",
    "check": "M4 12l5 5 11-11",
    "file": "M5 3h10l4 4v14H5z M9 11h6m-6 4h6",
}


def vector(name, color=SOFT, size=18):
    if name == "logo":
        shapes = f'<rect width="24" height="24" rx="7" fill="{MINT}"/><path d="M5 9v4m3.5-7v10M12 4v15m3.5-11v8M19 10v3" stroke="{INK}" stroke-width="2" stroke-linecap="round"/>'
    else:
        shapes = f'<path d="{PATHS[name]}" stroke="{color}" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{shapes}</svg>'.encode()
    ).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return pix


def glyph(name, color=SOFT, size=18):
    view = QLabel()
    view.setPixmap(vector(name, color, size))
    return view


def label(text, role=""):
    l = QLabel(text)
    l.setTextFormat(Qt.PlainText)
    l.setObjectName(role)
    return l


def button(text, callback=None, icon="", role="", color=SOFT):
    b = QPushButton(text)
    b.setObjectName(role)
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoDefault(False)
    if icon:
        b.setIcon(QIcon(vector(icon, color)))
        b.setIconSize(QSize(18, 18))
    if callback:
        b.clicked.connect(callback)
    return b


def box(horizontal=False, margin=0, gap=12, role=""):
    w = QFrame() if role else QWidget()
    w.setObjectName(role)
    lay = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    lay.setContentsMargins(*((margin,) * 4 if isinstance(margin, int) else margin))
    lay.setSpacing(gap)
    return w, lay


def row(parent, *widgets, gap=10):
    h = QHBoxLayout()
    h.setSpacing(gap)
    for w in widgets:
        if w is None:
            h.addStretch()
        elif isinstance(w, tuple):
            h.addWidget(*w)
        else:
            h.addWidget(w)
    parent.addLayout(h)
    return h


def field(placeholder):
    v = QLineEdit()
    v.setPlaceholderText(placeholder)
    v.setAccessibleName(placeholder)
    return v


class Combo(QComboBox):
    def __init__(self, items=()):
        super().__init__()
        self.addItems(items)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.drawPixmap(self.width() - 30, (self.height() - 16) // 2, vector("down", size=16))
        p.end()

    def wheelEvent(self, e):
        e.ignore()


def confirm(parent, title, msg):
    d = QMessageBox(QMessageBox.Question, title, "", QMessageBox.Yes | QMessageBox.Cancel, parent)
    d.setTextFormat(Qt.PlainText)
    d.setText(msg)
    d.setDefaultButton(QMessageBox.Cancel)
    return d.exec() == QMessageBox.Yes


def theme(app):
    app.setStyle("Fusion")
    font = QFont()
    font.setFamilies(["Lato", "Segoe UI", "Noto Sans", "Arial"])
    font.setPointSize(11)
    app.setFont(font)
    palette = app.palette()
    for role, value in [
        ("Window", "#111419"),
        ("Base", "#101319"),
        ("Text", "#edf2f8"),
        ("WindowText", "#edf2f8"),
        ("Button", "#242a33"),
        ("ButtonText", "#edf2f8"),
        ("Highlight", "#21574e"),
        ("HighlightedText", "#ffffff"),
        ("PlaceholderText", "#8995a7"),
        ("ToolTipBase", "#27303a"),
        ("ToolTipText", "#ffffff"),
    ]:
        palette.setColor(getattr(QPalette, role), QColor(value))
    app.setPalette(palette)
    app.setWindowIcon(QIcon(vector("logo", size=48)))
    app.setStyleSheet("""
    QWidget {color: #eef2f6; selection-background-color:#205449;}
    QWidget#canvas, QDialog, QMessageBox {background:#111419;}
    QFrame#sidebar {background:#161a20; border-right:1px solid #282e37;}
    QFrame#card {background:#1a1f27; border:1px solid #2c333f; border-radius:14px;}
    QFrame#segment {background:#10141a; border:1px solid #2b323c; border-radius:10px;}
    QLabel#brand {font-size:22px; font-weight:900; letter-spacing:-0.6px;}
    QLabel#title {font-size:30px; font-weight:900; letter-spacing:-0.6px;}
    QLabel#section {font-size:18px; font-weight:800;}
    QLabel#muted, QCheckBox {color:#b1bdcc;}
    QLabel#caption {font-size:13px; color:#a6b2c2; font-weight:600;}
    QLabel#eyebrow {color:#929fb1; font-size:11px; font-weight:800; letter-spacing:1.6px;}
    QLabel#success {color:#71e9c4; font-weight:700;}
    QLabel#error {color:#ffab93;}
    QLabel#pill {background:#203d38; color:#82edca; border-radius:7px; padding:5px 10px; font-size:13px;}
    QPushButton {background:#252c36; border:1px solid #384351; border-radius:8px; padding:0 14px; min-height:38px; font-weight:700;}
    QPushButton:hover {background:#303b48; border-color:#526477;}
    QPushButton:pressed {background:#141a21;}
    QPushButton#primary {background:#69e5bc; color:#09261f; border-color:#69e5bc; min-height:43px; padding:0 24px; font-size:16px; font-weight:800;}
    QPushButton#primary:hover {background:#8df5d2;}
    QPushButton#nav,QPushButton#seg,QPushButton#flat {background:transparent; border:1px solid transparent; color:#b3bfce;}
    QPushButton#flat {padding:0 6px; min-height:30px; font-size:14px;}
    QPushButton#nav {text-align:left; padding:0 14px; min-height:43px;}
    QPushButton#seg {padding:0 9px; min-height:36px; font-size:14px;}
    QPushButton#nav:hover,QPushButton#seg:hover,QPushButton#flat:hover {background:#282f3a; color:white;}
    QPushButton#nav:checked,QPushButton#seg:checked {background:#203c37; color:#7aeac5;}
    QPushButton#seg:checked {border:1px solid #326357;}
    QLineEdit,QComboBox,QPlainTextEdit,QListWidget,QTableWidget,QTextBrowser {
      background:#10141a; border:1px solid #343d49; border-radius:8px; padding:8px 12px;}
    QLineEdit,QComboBox {min-height:24px;}
    QComboBox {padding-right:32px;}
    QComboBox::drop-down {border:0; width:30px;}
    QComboBox QAbstractItemView {background:#202630; outline:none; padding:5px; selection-background-color:#285349;}
    QComboBox QAbstractItemView::item {padding:7px; min-height:24px;}
    QCheckBox {spacing:8px;}
    QCheckBox::indicator {width:16px; height:16px; background:#10141a; border:1px solid #526072; border-radius:5px;}
    QCheckBox::indicator:checked {background:#69e5bc; border:4px solid #275448; width:10px; height:10px;}
    QTableWidget,QListWidget {padding:4px; outline:none;}
    QHeaderView::section {background:#1e242d; border:0; padding:9px; color:#aab8ca; font-weight:700;}
    QListWidget::item {padding:8px; border-radius:5px;}
    QListWidget::item:selected,QTableWidget::item:selected {background:#235148;}
    QListWidget::item:hover {background:#29343d;}
    QTabWidget::pane {border:1px solid #303a46;background:#1a1f27;border-radius:10px;top:3px;}
    QTabBar::tab {background:#1a1f27;color:#c5ceda;padding:10px 20px;margin-right:5px;border-radius:7px;font-weight:700;}
    QTabBar::tab:hover {background:#2a333d;}
    QTabBar::tab:selected {background:#214139;color:#8af0ce;}
    QTabBar::tab:disabled {color:#778597;}
    QSlider::groove:horizontal {background:#34414e;height:6px;border-radius:3px;}
    QSlider::sub-page:horizontal {background:#419d83;border-radius:3px;}
    QSlider::handle:horizontal {background:#69e5bc;width:16px;margin:-5px 0;border-radius:8px;}
    QDateTimeEdit {background:#10141a;border:1px solid #343d49;padding:6px 10px;min-height:26px;border-radius:6px;}
    QListWidget::indicator {width:14px;height:14px;border:1px solid #688198;border-radius:4px;}
    QListWidget::indicator:checked {background:#69e5bc;border:3px solid #326357;width:10px;height:10px;}
    QListWidget::item {min-height:20px;}
    QScrollArea {border:none;}
    QScrollBar:vertical {width:10px;background:transparent;}
    QScrollBar::handle:vertical {background:#414d5d; min-height:32px; border-radius:5px;}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
    QProgressBar {background:#252d37; border:0; border-radius:4px; min-height:8px; max-height:8px;}
    QProgressBar::chunk {background:#69e5bc; border-radius:4px;}
    QPushButton:focus,QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QListWidget:focus,QTableWidget:focus,QCheckBox:focus {border:1px solid #69e5bc;}
    QPushButton:disabled {background:#222832; color:#8390a1; border-color:#2c3540;}
    """)
