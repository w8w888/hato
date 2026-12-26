#!/bin/bash
# Makes Hato's Linux packages: a .deb, and a .tar.gz with an installer for other distributions. Usage: linux/build.sh [folder]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$here/.."; to="${1:-$here/build}"
version="$(tr -d '[:space:]' < "$root/VERSION")"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir -p "$to"; to="$(cd "$to" && pwd)"
umask 022

app="$work/app" desktop="$work/desktop/io.github.w8w888.hato"
mkdir -p "$app" "$work/desktop"
install -m 644 "$here"/{views,window,manual}.py "$root"/src/hato_{core,receiver}.py "$root"/{MANUAL.md,VERSION,LICENSE} "$app/"
install -m 755 "$here/hato.py" "$app/"
install -m 644 "$here/io.github.w8w888.hato.desktop" "$desktop.desktop"
install -m 644 "$here/hato.png" "$desktop.png"

# For any distribution
tar="$work/Hato-$version-linux"
mkdir "$tar"; cp -r "$app" "$work/desktop" "$tar/"; install -m 755 "$here/install.sh" "$tar/"
tar -C "$work" --owner=0 --group=0 --sort=name -czf "$to/Hato-$version-linux.tar.gz" "Hato-$version-linux"

# For Debian, Ubuntu and their relatives
deb="$work/deb"
mkdir -p "$deb/DEBIAN" "$deb/usr/bin" "$deb/usr/share/hato"
cp -r "$app/." "$deb/usr/share/hato/"
install -Dm 644 "$desktop.desktop" -t "$deb/usr/share/applications/"
install -Dm 644 "$desktop.png" -t "$deb/usr/share/icons/hicolor/256x256/apps/"
ln -s ../share/hato/hato.py "$deb/usr/bin/hato"
mkdir -p "$deb/usr/share/doc/hato"; cp "$root/LICENSE" "$deb/usr/share/doc/hato/copyright"
cat > "$deb/DEBIAN/control" <<END
Package: hato
Version: $version
Architecture: all
Maintainer: w8w888 <43711543+w8w888@users.noreply.github.com>
Installed-Size: $(du -sk "$deb/usr" | cut -f1)
Depends: python3 (>= 3.9), python3-gi, gir1.2-gtk-4.0 (>= 4.12), gir1.2-adw-1 (>= 1.5)
Recommends: gir1.2-gsound-1.0, fonts-noto-cjk
Section: net
Priority: optional
Homepage: https://github.com/w8w888/hato
Description: unofficial app for SSTP Bottle
 Hato receives messages from SSTP Bottle, the message-in-a-bottle service for
 ukagaka desktop ghosts, and passes them to a ghost program on your computer.
 It also sends messages, votes, and keeps a searchable log.
END
dpkg-deb --root-owner-group --build "$deb" "$to/Hato-$version-linux.deb" > /dev/null
ls -l "$to"/Hato-"$version"-linux.*
