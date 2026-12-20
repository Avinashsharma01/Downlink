# Contributing to Downlink

Use [issues](https://github.com/Avinashsharma01/Downlink/issues/new/choose) for reproducible bugs and feature proposals. Explain the workflow you want to improve and include the expected result. For a security concern, follow [SECURITY.md](SECURITY.md).

## Development setup

Use a Linux desktop, Git, [uv](https://docs.astral.sh/uv/), Python 3.12 and FFmpeg. On Ubuntu 24.04, these packages cover the system dependencies for development and installer checks.

```sh
sudo apt install git ffmpeg python3-venv desktop-file-utils zenity libgl1 libegl1 \
  libdbus-1-3 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 \
  libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 \
  libx11-xcb1 libfontconfig1
uv sync --locked --python 3.12
./run.sh
```

## Before a pull request

1. Create a branch from `main`. Keep each change focused and include a regression test where possible.
2. Run the checks below. The media tests serve generated files on a temporary loopback port and need FFmpeg and FFprobe. Use fixtures without private links or credentials.
3. Describe the change and your test results. Include a screenshot for visible changes. To refresh the sample screenshots, run `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/screenshots.py` from the repository root.

```sh
uvx ruff@0.17.8 check downlink tests scripts packaging
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -v
```

When updating yt-dlp, change the pin in `pyproject.toml`, run `uv lock` and review the output of `.venv/bin/python -m downlink.catalog` after syncing. Reconcile inventory tests, deprecated options and [the coverage plan](PLan.md) with the new parser.

## Packaging and releases

On Debian or Ubuntu, install `dpkg` and the packages above. Use Python 3.11 or later for the system `python3`. Run these scripts as an ordinary user.

```sh
scripts/build-release.sh
scripts/test-install.sh
```

The build produces a Debian package, a Python installer, a wheel, a source archive and checksums under `release/v<version>/`. The installer test uses a temporary home, checks the desktop files and embedded installer, opens the app offscreen, calls yt-dlp and verifies that uninstall preserves the library.

For maintainers making a release, update the version, lockfile, README links and changelog together. Write `docs/releases/v<version>.md`. After the checks pass on `main`, tag the reviewed commit with an annotated tag such as `v0.2.0` and push that tag. The [workflow](.github/workflows/ci.yml) checks the tag against the package version, builds fresh files and publishes them to GitHub Releases. A manual run on the same tag can retry a failed build before publication. Never move a published tag.
