#!/bin/sh
# Exercise desktop integration in a disposable home, with no writes to the real user profile.
set -eu
cd "$(dirname "$0")/.."
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
cd "release/v$version"
sha256sum -c SHA256SUMS
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox/test home" QT_QPA_PLATFORM=offscreen
export XDG_DATA_HOME="$HOME/.local/share" XDG_CACHE_HOME="$HOME/.cache" XDG_CONFIG_HOME="$HOME/.config"
unset DISPLAY WAYLAND_DISPLAY
mkdir -p "$HOME"
installer="Downlink-$version-linux.pyz"
deb="downlink-yt_${version}_amd64.deb"
dpkg-deb -x "$deb" "$sandbox/deb"
cmp "$installer" "$sandbox/deb/usr/share/downlink-yt/setup.pyz"
desktop-file-validate "$sandbox/deb/usr/share/applications/downlink-yt.desktop"
# Refuse to overwrite a pre-existing command and support repeat installation.
mkdir -p "$HOME/.local/bin"
echo unrelated > "$HOME/.local/bin/downlink"
if python3 "$installer"; then
    echo 'Installer overwrote an unrelated command.' >&2
    exit 1
fi
grep -qx unrelated "$HOME/.local/bin/downlink"
mv "$HOME/.local/bin/downlink" "$sandbox/original"
python3 "$installer"
python3 "$installer"
desktop-file-validate "$XDG_DATA_HOME/applications/downlink-yt.desktop"
test -x "$HOME/.local/bin/downlink"
"$XDG_DATA_HOME/downlink-yt/current/bin/python" -I - <<'PY'
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from downlink.window import Window
from downlink.style import theme
app = QApplication([])
app.setApplicationName('Downlink')
theme(app)
window = Window()
window.show()
window.tool('--version')
QTimer.singleShot(15000, app.quit)
window.running.done.connect(app.quit)
app.exec()
assert not window.pending and 'Completed' in window.log.toPlainText(), window.log.toPlainText()
window.close()
PY
python3 "$installer" --uninstall
test ! -L "$HOME/.local/bin/downlink"
test ! -e "$XDG_DATA_HOME/applications/downlink-yt.desktop"
test -f "$XDG_DATA_HOME/Downlink/library.sqlite"
# Exercise the embedded first-run setup and wait for the GUI lock.
python3 -I - "$sandbox/deb/usr/share/downlink-yt/setup.pyz" <<'PY'
from pathlib import Path
import subprocess
import sys
import time

lock = Path.home()/'.local/share/Downlink/app.lock'
assert not lock.exists()
with subprocess.Popen([sys.executable, '-I', sys.argv[1], '--system-launch']) as app:
    try:
        for _ in range(1200):
            if app.poll() is not None:
                raise RuntimeError(f'Debian first launch exited with {app.returncode}')
            if lock.exists():
                time.sleep(1)
                assert app.poll() is None
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('Debian first launch timed out')
    finally:
        app.terminate()
PY
echo 'User install, engine check, uninstall and Debian first launch passed.'
