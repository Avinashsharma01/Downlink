"""Immutable-at-dispatch settings, CLI compilation and privacy rules."""

import os
import re
import shlex
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from .catalog import INDEX

MODES = {
    "Video": (
        ["Best available", "2160p", "1440p", "1080p", "720p", "480p", "360p"],
        ["Automatic", "MP4", "MKV", "WebM"],
    ),
    "Audio": (
        ["Best available", "320K", "256K", "192K", "128K", "96K"],
        ["MP3", "M4A", "Opus", "FLAC", "WAV", "Vorbis", "AAC", "Best"],
    ),
    "Subtitles": (
        ["English", "All languages", "Spanish", "French", "German", "Hindi", "Japanese"],
        ["Original", "SRT", "VTT", "ASS", "LRC"],
    ),
    "Metadata": (
        ["Info JSON", "Description", "Thumbnail", "All files"],
        ["Video only", "Include comments"],
    ),
    "CLI": ([], []),
}
LANGS = ["en.*", "all,-live_chat", "es.*", "fr.*", "de.*", "hi.*", "ja.*"]
PRIVATE = {
    "--password",
    "--video-password",
    "--twofactor",
    "--username",
    "--ap-username",
    "--ap-password",
    "--client-certificate-password",
    "--client-certificate",
    "--client-certificate-key",
    "--cookies",
    "--cookies-from-browser",
    "--proxy",
    "--geo-verification-proxy",
    "--add-headers",
    "--extractor-args",
    "--netrc-cmd",
    "--referer",
    "--exec",
    "--exec-before-download",
    "--downloader-args",
    "--postprocessor-args",
    "--alias",
    "--config-locations",
    "--sponsorblock-api",
}
REVIEW = PRIVATE | {
    "--plugin-dirs",
    "--use-postprocessor",
    "--remote-components",
    "--js-runtimes",
    "--downloader",
    "--ffmpeg-location",
    "--no-check-certificates",
    "--prefer-insecure",
    "--enable-file-urls",
    "--force-overwrites",
    "--rm-cache-dir",
    "--update",
    "--update-to",
    "--mark-watched",
    "--print-traffic",
    "--write-pages",
    "--dump-pages",
    "--paths",
    "--output",
    "--print-to-file",
    "--force-write-archive",
    "--netrc",
    "--load-info-json",
    "--batch-file",
    "--post-overwrites",
}
INSPECT = {
    "--playlist-items",
    "--no-playlist",
    "--yes-playlist",
    "--default-search",
    "--socket-timeout",
    "--force-ipv4",
    "--force-ipv6",
    "--use-extractors",
    "--enable-file-urls",
    "--format-sort",
    "--proxy",
    "--add-headers",
    "--cookies-from-browser",
}
STANDALONE = {
    "--help",
    "--version",
    "--list-extractors",
    "--extractor-descriptions",
    "--ap-list-mso",
    "--list-impersonate-targets",
    "--update",
    "--update-to",
    "--rm-cache-dir",
    "--batch-file",
    "--load-info-json",
    "--config-locations",
}
# Avoid adding progress or --no-simulate to user-selected reporting modes.
REPORT = {
    "--print",
    "--print-to-file",
    "--simulate",
    "--dump-json",
    "--dump-single-json",
    "--list-formats",
    "--list-thumbnails",
    "--list-subs",
    "--progress-template",
    "--no-progress",
    "--quiet",
    "--get-url",
    "--get-title",
    "--get-id",
    "--get-thumbnail",
    "--get-description",
    "--get-duration",
    "--get-filename",
    "--get-format",
    "--print-json",
}
PERCENT = "download:DL_PROGRESS %(progress._percent_str)s %(progress._speed_str)s %(progress._eta_str)s"
PATH_MARKER = "after_move:DL_FILE %(filepath)j"
URL = re.compile(r'(?i)(?:https?|ftp|socks[45]h?)://[^\s"<>]+')


def canonical(row):
    return INDEX[row[0]].key


def sensitive(row):
    return canonical(row) in PRIVATE or any(URL.search(x) for x in row[1:])


def protected_url(s):
    try:
        parts = urlsplit(s)
        return bool(
            parts.query
            or parts.fragment
            or parts.username
            or parts.password
            or parts.scheme not in ("http", "https")
        )
    except ValueError:
        return True


def scrub(text, job):
    # Extractors can report just the resource ID or the last path component.
    for value in [*job.sources, *(v for r in job.extra if sensitive(r) for v in r[1:])]:
        if not value:
            continue
        text = text.replace(value, "[private]")
        if "://" in value:
            try:
                parts = urlsplit(value)
            except ValueError:
                continue
            for token in (
                parts.query,
                parts.fragment,
                parts.password,
                *(v for _, v in parse_qsl(parts.query)),
            ):
                if token and len(token) > 2:
                    text = text.replace(token, "[private]")
    text = re.sub(
        r"(?i)\b(authorization|cookie|set-cookie|proxy-authorization)\s*:[^\n]*", r"\1: [private]", text
    )
    return URL.sub("[link]", text)


def mode_args(mode, quality, container, playlist, auto):
    if mode == "CLI":
        return []
    result = ["--yes-playlist" if playlist else "--no-playlist"]
    if mode == "Video":
        if quality != "Best available":
            # Respects vertical video and avoids dropping direct media with unknown dimensions.
            result += ["-S", "res:" + quality[:-1]]
        if container != "Automatic":
            fmt = container.lower()
            if fmt == "mp4":
                result += ["-t", "mp4"]
            else:
                result += ["--merge-output-format", fmt, "--remux-video", fmt]
    elif mode == "Audio":
        result += [
            "-x",
            "--audio-format",
            container.lower(),
            "--audio-quality",
            "0" if quality == "Best available" else quality,
        ]
    elif mode == "Subtitles":
        result += [
            "--skip-download",
            "--write-subs",
            "--sub-langs",
            LANGS[MODES[mode][0].index(quality)],
        ]
        if auto:
            result += ["--write-auto-subs"]
        if container != "Original":
            result += ["--convert-subs", container.lower()]
    elif mode == "Metadata":
        result += ["--skip-download"]
        for label, flag in [
            ("Info JSON", "--write-info-json"),
            ("Description", "--write-description"),
            ("Thumbnail", "--write-thumbnail"),
        ]:
            if quality in (label, "All files"):
                result.append(flag)
        if container == "Include comments":
            result += ["--write-comments", "--write-info-json"]
    return result


@dataclass
class Job:
    sources: list[str]
    folder: str
    mode: str = "Video"
    quality: str = "Best available"
    container: str = "Automatic"
    playlist: bool = False
    auto: bool = False
    extra: list[list[str]] = field(default_factory=list)
    native: bool = False
    plugins: bool = False
    simulate: bool = False
    stdin_file: str = ""
    stdout_file: str = ""

    @property
    def needs_input(self):
        return any(
            canonical(row) in ("--config-locations", "--batch-file", "--load-info-json")
            and row[1] == "-"
            for row in self.extra
        )

    @property
    def binary(self):
        return any(canonical(row) == "--output" and row[1] in ("-", "default:-") for row in self.extra)

    @property
    def keys(self):
        return {canonical(r) for r in self.extra}

    def validate(self, inspect=False):
        if self.mode not in MODES:
            raise ValueError("Unknown mode")
        if self.mode != "CLI" and (
            self.quality not in MODES[self.mode][0] or self.container not in MODES[self.mode][1]
        ):
            raise ValueError("Invalid preset")
        if not self.sources and (inspect or not self.keys & STANDALONE):
            raise ValueError("Add a source link first.")
        if not self.folder.strip() or not Path(self.folder).is_absolute():
            raise ValueError("Choose an absolute destination folder.")
        if any("\0" in x for x in [self.folder, *self.sources]):
            raise ValueError("Invalid input")
        for row in self.extra:
            INDEX[row[0]].validate(row[1:])
        if inspect:
            return
        if self.needs_input and not self.stdin_file:
            raise ValueError("Select the file to send to stdin.")
        if self.binary and not self.simulate and not self.stdout_file:
            raise ValueError("Select a new file for binary stdout.")
        if self.stdout_file and Path(self.stdout_file).exists():
            raise ValueError("Use a new filename for stdout. Existing files will not be overwritten.")

    @property
    def review(self):
        flags = sorted(self.keys & REVIEW)
        if self.native:
            flags.append("Native configuration files")
        if self.plugins:
            flags.append("Installed plugins")
        return flags

    @property
    def managed(self):
        return (
            self.mode != "CLI"
            and not self.native
            and not any(
                canonical(row) in ("--format", "--match-filters", "--break-match-filters")
                and row[1] == "-"
                for row in self.extra
            )
            and not self.binary
            and not self.stdout_file
            and not self.keys & (REPORT | STANDALONE | {"--config-locations", "--alias"})
            and not self.simulate
        )

    def argv(self, inspect=False, redact=False):
        args = [] if self.native and not inspect else ["--ignore-config"]
        if not self.plugins or inspect:
            args += ["--no-plugin-dirs"]
        if self.mode != "CLI" and shutil.which("node"):
            args += ["--js-runtimes", "node"]
        if inspect:
            args += [
                "--simulate",
                "--dump-json",
                "--no-cache-dir",
                "--no-mark-watched",
                "--no-flat-playlist" if inspect == "detail" else "--flat-playlist",
                "--yes-playlist" if self.playlist else "--no-playlist",
                "--max-downloads",
                "100",
            ]
            if "--playlist-items" not in self.keys:
                args += ["--playlist-items", "1:100"]
        elif self.mode != "CLI":
            args += [
                "-P",
                self.folder,
                *mode_args(self.mode, self.quality, self.container, self.playlist, self.auto),
            ]
            if self.managed:
                args += [
                    "--no-simulate",
                    "--newline",
                    "--progress",
                    "--progress-template",
                    PERCENT,
                    "--print",
                    PATH_MARKER,
                ]
        for row in self.extra:
            if inspect and canonical(row) not in INSPECT:
                continue
            args += [row[0], *(["[private]"] * (len(row) - 1))] if redact and sensitive(row) else row
        if not inspect and self.simulate:
            args += ["--simulate", "--print", "%(title)s • %(format)s"]
        if self.sources:
            args += [
                "--",
                *("[private link]" if redact and protected_url(s) else s for s in self.sources),
            ]
        return args

    def preview(self):
        import sys

        cmd = shlex.join([sys.executable, "-I", "-m", "yt_dlp", *self.argv(redact=True)])
        if not self.plugins:
            cmd = "YTDLP_NO_PLUGINS=1 " + cmd
        return "cd " + shlex.quote(self.folder) + " && " + cmd

    def profile(self):
        if any(sensitive(r) for r in self.extra):
            raise ValueError("Remove private arguments before saving a profile or exporting options.")
        data = asdict(self)
        data.update(sources=[], simulate=False, stdin_file="", stdout_file="")
        return data

    def snapshot(self):
        # No credentials, URL queries, raw config or trusted execution options on disk.
        if self.review or self.extra or any(protected_url(s) for s in self.sources):
            return None
        return asdict(self)

    def title(self):
        if not self.sources:
            return next(iter(self.keys & STANDALONE), "CLI")
        try:
            host = urlsplit(self.sources[0]).hostname or "Source"
        except ValueError:
            host = "Source"
        return host + (f"  +{len(self.sources) - 1}" if len(self.sources) > 1 else "")


def environment(job, inspect=False):
    env = os.environ.copy()
    if inspect or not job.plugins:
        env["YTDLP_NO_PLUGINS"] = "1"
    else:
        env.pop("YTDLP_NO_PLUGINS", None)
    return env
