"""Linux installer, also used by the Debian launcher for per-user dependencies."""

import argparse
import fcntl
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HOME = Path.home()
DATA = Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share")
ROOT = DATA / "downlink-yt"
DESKTOP = DATA / "applications/downlink-yt.desktop"
ICON = DATA / "icons/hicolor/scalable/apps/downlink-yt.svg"
COMMAND = HOME / ".local/bin/downlink"
MARKER = ROOT / ".downlink-install"
ARCHIVE = Path(sys.argv[0]).resolve()


def check_owned():
    if ROOT.is_symlink() or (ROOT.exists() and not MARKER.is_file()):
        raise RuntimeError(f"Cannot modify an unmanaged directory at {ROOT}.")


def check_launchers():
    if COMMAND.is_symlink() and COMMAND.readlink() == ROOT / "current/bin/downlink":
        pass
    elif COMMAND.exists() or COMMAND.is_symlink():
        raise RuntimeError(f"An unrelated command exists at {COMMAND}.")
    for path in (DESKTOP, ICON):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise RuntimeError(f"Cannot replace {path}.")
    if DESKTOP.exists() and "X-Downlink-User=true" not in DESKTOP.read_text():
        raise RuntimeError(f"An unrelated desktop entry exists at {DESKTOP}.")
    saved_icon = ROOT / "downlink.svg"
    if ICON.exists() and (not saved_icon.is_file() or ICON.read_bytes() != saved_icon.read_bytes()):
        raise RuntimeError(f"An unrelated icon exists at {ICON}.")


def uninstall():
    check_owned()
    if not ROOT.exists():
        print("No user installation found.")
        return
    if COMMAND.is_symlink() and COMMAND.readlink() == ROOT / "current/bin/downlink":
        COMMAND.unlink()
    if DESKTOP.is_file() and "X-Downlink-User=true" in DESKTOP.read_text():
        DESKTOP.unlink()
    if (
        ICON.is_file()
        and (ROOT / "downlink.svg").is_file()
        and ICON.read_bytes() == (ROOT / "downlink.svg").read_bytes()
    ):
        ICON.unlink()
    shutil.rmtree(ROOT)
    print("Removed the user installation. Downloads, history and profiles are preserved.")


def register(bundle):
    command = ROOT / "current/bin/downlink"
    for path in (COMMAND, ICON, DESKTOP):
        path.parent.mkdir(parents=True, exist_ok=True)
    if not COMMAND.is_symlink():
        COMMAND.symlink_to(command)
    svg = bundle.read("downlink.svg")
    (ROOT / "downlink.svg").write_bytes(svg)
    ICON.write_bytes(svg)
    desktop = bundle.read("downlink.desktop").decode()
    target = str(COMMAND).replace("%", "%%")
    for char in ("\\", '"', "`", "$"):
        target = target.replace(char, "\\" + char)
    desktop = desktop.replace("Exec=downlink", f'Exec="{target}"')
    DESKTOP.write_text(desktop + "X-Downlink-User=true\n")


def deploy(bundle, folder):
    folder.parent.mkdir(parents=True, exist_ok=True)
    print("Preparing a private Python environment for Downlink…", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        wheel = next(n for n in bundle.namelist() if n.endswith(".whl"))
        for name in (wheel, "requirements.txt"):
            (Path(tmp) / name).write_bytes(bundle.read(name))
        subprocess.run([sys.executable, "-I", "-m", "venv", str(folder)], check=True)
        python = str(folder / "bin/python")
        pip = [
            python,
            "-I",
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            "--no-input",
            "--only-binary=:all:",
        ]
        subprocess.run([*pip, "--require-hashes", "-r", str(Path(tmp) / "requirements.txt")], check=True)
        subprocess.run([*pip, "--no-deps", "--no-index", str(Path(tmp) / wheel)], check=True)
        subprocess.run([python, "-I", "-c", "import downlink.window, yt_dlp"], check=True)
        (folder / ".ready").touch()


def prepare(folder, bundle, desktop):
    if (folder / ".ready").exists():
        return
    dialog = None
    if (
        desktop
        and sys.stdout.isatty() is False
        and shutil.which("zenity")
        and (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"))
    ):
        dialog = subprocess.Popen(
            [
                "zenity",
                "--progress",
                "--pulsate",
                "--auto-close",
                "--no-cancel",
                "--title=Downlink",
                "--text=Downloading and installing the Python dependencies for Downlink…",
            ],
            stdin=subprocess.PIPE,
        )
    try:
        deploy(bundle, folder)
    finally:
        if dialog:
            dialog.stdin.close()
            dialog.wait()


def main():
    parser = argparse.ArgumentParser(description="Install Downlink for the current Linux user.")
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--uninstall", action="store_true", help="Remove user installation and launchers")
    flags.add_argument("--system-launch", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise RuntimeError("Run Downlink as a regular user, without sudo.")
    if args.uninstall:
        uninstall()
        return
    if sys.version_info < (3, 11) or sys.platform != "linux":
        raise RuntimeError("Linux and Python 3.11 or newer are required.")
    # System packages use a separate, disposable cache and own their menu entry.
    if args.system_launch:
        root = Path(os.getenv("XDG_CACHE_HOME") or HOME / ".cache") / "downlink-yt"
    else:
        check_owned()
        check_launchers()
        root = ROOT
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not args.system_launch:
        MARKER.touch()
    build = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()[:16]
    env = root / f"{sys.implementation.cache_tag}-{build}"
    with (root / "install.lock").open("a") as lock, zipfile.ZipFile(ARCHIVE) as bundle:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prepare(env, bundle, args.system_launch)
        if not args.system_launch:
            link = root / "next"
            link.unlink(missing_ok=True)
            link.symlink_to(env.name)
            link.replace(root / "current")
            register(bundle)
    if args.system_launch:
        os.execv(env / "bin/python", [str(env / "bin/python"), "-I", "-m", "downlink"])
    print(f"Installed. Open Downlink in the application menu or run {COMMAND}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        message = (
            f"Downlink setup failed. {exc}\nCheck your internet connection and Python venv installation."
        )
        if "--system-launch" in sys.argv and shutil.which("zenity") and not sys.stderr.isatty():
            subprocess.run(["zenity", "--error", "--no-markup", "--text=" + message], check=False)
        sys.exit(message)
