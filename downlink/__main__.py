import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox

from .style import theme
from .window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Downlink")
    theme(app)
    data = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = QLockFile(str(data / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None, "Downlink", "Another instance is open or the library is unavailable.")
        return 1
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
