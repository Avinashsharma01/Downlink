#!/bin/sh
# Run from a source checkout with uv, Python 3.11+, dpkg-deb and desktop-file-utils.
set -eu
cd "$(dirname "$0")/.."
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
if [ "${1:-v$version}" != "v$version" ]; then
    echo "Tag must match v$version in pyproject.toml." >&2
    exit 1
fi
target="release/v$version"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$target" "$work/files" "$work/output"
desktop-file-validate packaging/downlink.desktop
uv build --out-dir "$work/output"
wheel="downlink_yt-$version-py3-none-any.whl"
pyz="Downlink-$version-linux.pyz"
deb="downlink-yt_${version}_amd64.deb"
cp "$work/output/$wheel" LICENSE packaging/downlink.svg packaging/downlink.desktop "$work/files/"
cp packaging/installer.py "$work/files/__main__.py"
uv export --locked --no-dev --no-emit-project --no-header --format requirements.txt > "$work/files/requirements.txt"
python3 -m zipapp "$work/files" -c -p "/usr/bin/env python3" -o "$work/output/$pyz"

root="$work/debian"
mkdir -p "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/downlink-yt" \
    "$root/usr/share/applications" "$root/usr/share/icons/hicolor/scalable/apps" "$root/usr/share/doc/downlink-yt"
install -m 644 packaging/downlink.desktop "$root/usr/share/applications/downlink-yt.desktop"
install -m 644 packaging/downlink.svg "$root/usr/share/icons/hicolor/scalable/apps/downlink-yt.svg"
install -m 644 LICENSE "$root/usr/share/doc/downlink-yt/copyright"
install -m 644 "$work/output/$pyz" "$root/usr/share/downlink-yt/setup.pyz"
cat > "$root/usr/bin/downlink" <<'LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 -I /usr/share/downlink-yt/setup.pyz --system-launch
LAUNCHER
chmod 755 "$root/usr/bin/downlink"
cat > "$root/DEBIAN/control" <<CONTROL
Package: downlink-yt
Version: $version
Architecture: amd64
Maintainer: Avinash Sharma <155890004+Avinashsharma01@users.noreply.github.com>
Section: net
Priority: optional
Homepage: https://github.com/Avinashsharma01/Downlink
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Depends: python3 (>= 3.11), python3-venv, ca-certificates, ffmpeg, zenity, libgl1, libegl1, libdbus-1-3, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-shape0, libxcb-xinerama0, libxcb-xkb1, libx11-xcb1, libfontconfig1, libc6 (>= 2.34)
Description: Desktop media downloader and converter for yt-dlp
 Inspect streams, plan batches and follow playlists with Downlink.
 First launch downloads pinned Python wheels from PyPI into a private
 user environment. Internet access is required for setup.
CONTROL
dpkg-deb --root-owner-group --build "$root" "$work/output/$deb"
(
    cd "$work/output"
    sha256sum "$deb" "$pyz" "$wheel" "downlink_yt-$version.tar.gz" > SHA256SUMS
    sha256sum -c SHA256SUMS
)
for name in "$pyz" "$deb" "$wheel" "downlink_yt-$version.tar.gz" SHA256SUMS; do
    cp "$work/output/$name" "$target/"
done
printf 'Release files in %s\n' "$target"
