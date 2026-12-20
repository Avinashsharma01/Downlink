<p align="center">
  <img src="packaging/downlink.svg" width="76" alt="">
</p>
<h1 align="center">Downlink</h1>
<p align="center">A Linux desktop app for choosing streams, downloading playlists and editing local media with yt-dlp and FFmpeg.</p>
<p align="center">
  <a href="https://github.com/Avinashsharma01/Downlink/releases/latest"><img alt="Download 0.2.0" src="https://img.shields.io/badge/download-v0.2.0-66dfbf"></a>
  <a href="https://github.com/Avinashsharma01/Downlink/actions/workflows/ci.yml"><img alt="Build and test" src="https://github.com/Avinashsharma01/Downlink/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>
<p align="center">
  <a href="#install">Install</a> · <a href="docs/usage.md">User guide</a> · <a href="CHANGELOG.md">Changelog</a> · <a href="CONTRIBUTING.md">Contribute</a> · <a href="https://github.com/Avinashsharma01/Downlink/issues/new/choose">Report an issue</a>
</p>

![Downlink's new download screen with an example URL, MP4 output and a folder picker](docs/images/downlink.png)

## What can I do with Downlink?

- **Pick the exact stream.** Compare codecs, resolutions and estimated sizes. Pair a video with a specific audio language, select captions or save a single chapter.
- **Get several outputs in one batch.** Turn two links into two videos and two MP3s. Review likely duplicates, choose separate folders and run up to six jobs at once.
- **Follow playlists.** Save a public URL to the watchlist and check for new entries on demand or on a schedule. Each watch keeps its own download archive.
- **Work with files you already have.** Inspect tracks, trim a clip, export audio, resize a video or save a still frame.
- **Reuse your settings.** Save profiles, import a yt-dlp configuration or search 394 option spellings from the pinned engine. See the generated command before starting a job.

| Source Studio | Batch planner |
| --- | --- |
| [![Stream selection with example metadata](docs/images/studio.png)](docs/images/studio.png) | [![Batch planner with example links and output profiles](docs/images/batch.png)](docs/images/batch.png) |

## Install

Choose **one** installer for [v0.2.0](https://github.com/Avinashsharma01/Downlink/releases/tag/v0.2.0). Downlink needs a graphical Linux desktop and an internet connection for setup. The installers fetch pinned Python dependencies from PyPI and verify their hashes. Downlink runs its own copy of yt-dlp.

### Debian or Ubuntu on x86-64

Download the [Debian package](https://github.com/Avinashsharma01/Downlink/releases/download/v0.2.0/downlink-yt_0.2.0_amd64.deb). Open a terminal in the download folder and run the following on Debian 12 or Ubuntu 24.04 and newer.

```sh
sudo apt install ./downlink-yt_0.2.0_amd64.deb
```

Open **Downlink** from the application menu or run `downlink`. APT installs FFmpeg and the desktop libraries. The first launch sets up a private Python environment for your user in `~/.cache/downlink-yt`. Clearing this cache triggers setup again.

### Install for your user on Linux

Download [Downlink-0.2.0-linux.pyz](https://github.com/Avinashsharma01/Downlink/releases/download/v0.2.0/Downlink-0.2.0-linux.pyz). Use Python 3.11–3.14 with `venv`, FFmpeg, FFprobe and Qt's system libraries. This installer needs compatible binary wheels for your platform. The tested target is x86-64 Linux with glibc 2.34 or newer.

```sh
python3 Downlink-0.2.0-linux.pyz
```

Run this as your regular user. The installer adds an application menu entry and `~/.local/bin/downlink`. It stores the app under `~/.local/share/downlink-yt`.

**Other files** · [Python wheel](https://github.com/Avinashsharma01/Downlink/releases/download/v0.2.0/downlink_yt-0.2.0-py3-none-any.whl) · [Source distribution](https://github.com/Avinashsharma01/Downlink/releases/download/v0.2.0/downlink_yt-0.2.0.tar.gz) · [SHA-256 checksums](https://github.com/Avinashsharma01/Downlink/releases/download/v0.2.0/SHA256SUMS)

To verify a download, save `SHA256SUMS` alongside it and run `sha256sum --ignore-missing -c SHA256SUMS`. Check that your filename appears with `OK`.

## Your first download

1. Paste a URL you have permission to download. Turn on **Download full playlist** if you want all entries.
2. Press **Ctrl+I** to inspect available formats. Pick a stream or leave the quality preference in place.
3. Choose the output type and destination. Select **Download** for a single job or **Ctrl+B** to plan several jobs.
4. Follow progress in **Queue**. Open **Media library** to play the result or export a clip.

## User guide

The [illustrated user guide](docs/usage.md) walks through the app from your first link to a finished file. In builds with a **User guide** button under **Engine & tools**, press **F1** to open it in your browser. For the v0.2.0 installers, use the links below.

- [Save an MP3, subtitles or a thumbnail](docs/usage.md#choose-an-output)
- [Pick audio tracks, cut a clip or select playlist entries](docs/usage.md#choose-streams-captions-and-clips)
- [Plan multiple outputs](docs/usage.md#plan-multiple-outputs) and [manage the queue](docs/usage.md#queue-and-history)
- [Follow a channel](docs/usage.md#follow-channels-and-playlists) or [convert a local file](docs/usage.md#work-with-existing-media)
- [Keyboard shortcuts](docs/usage.md#keyboard-shortcuts) and [troubleshooting](docs/usage.md#troubleshooting)

## Limits and privacy

- Schedules run while Downlink is open. Interrupted jobs require manual review. Source availability depends on yt-dlp and the site.
- The editor includes 31 deprecated registrations that only issue warnings. The [coverage plan](PLan.md) tracks gaps such as dynamic aliases and interactive terminal behavior.
- Downlink keeps history, profiles and watch archives in the Qt data directory, usually `~/.local/share/Downlink/`. Saved watch URLs are plain text. Use public links without secrets.
- Review configurations before running them. Plugins, external commands and hooks can run with your permissions, including during simulation. Read the [security policy](SECURITY.md) before sharing logs.

## Update or remove

Close Downlink and use the same installation method with a newer release to update. To uninstall, choose the command for your installation. Both methods preserve your media and library.

```sh
# Debian package
sudo apt remove downlink-yt

# Per-user installation, from the folder containing the installer
python3 Downlink-0.2.0-linux.pyz --uninstall
```

## Run from source

Install [uv](https://docs.astral.sh/uv/), Git, FFmpeg and the desktop libraries listed in [CONTRIBUTING.md](CONTRIBUTING.md). Then run the following.

```sh
git clone https://github.com/Avinashsharma01/Downlink.git
cd Downlink
uv sync --locked --python 3.12
./run.sh
```

Bug reports, small fixes, documentation and tests are welcome. The [contributor guide](CONTRIBUTING.md) covers local checks and packaging.

## License and credits

Downlink is an independent project released under the [MIT License](LICENSE). It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp), [Qt for Python](https://doc.qt.io/qtforpython-6/) and [FFmpeg](https://ffmpeg.org/). Each dependency retains its own license. Only download or process content you have permission to use.
