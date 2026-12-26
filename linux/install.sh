#!/bin/bash
# Installs Hato for your account only, in ~/.local. To remove it: ./install.sh remove
# Your ID, settings and log are kept somewhere else, and neither of these touches them.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; id=io.github.w8w888.hato
to="$HOME/.local"; app="$to/lib/hato"; shares="${XDG_DATA_HOME:-$to/share}"
launcher="$to/bin/hato" entry="$shares/applications/$id.desktop" icon="$shares/icons/hicolor/256x256/apps/$id.png"
names=(hato.py views.py window.py manual.py hato_core.py hato_receiver.py MANUAL.md VERSION LICENSE)

if [ "${1:-}" = remove ]; then
    for n in "${names[@]}"; do rm -f "$app/$n"; done
    rm -f "$launcher" "$entry" "$icon"
    if [ -d "$app" ]; then rm -rf "$app/__pycache__"; rmdir --ignore-fail-on-non-empty "$app"; fi
    echo "Hato was removed. Your ID, settings and log are still in $shares/hato."
    exit
fi

if ! /usr/bin/python3 -c '
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw
assert (Adw.get_major_version(), Adw.get_minor_version()) >= (1, 5)' 2> /dev/null; then
    echo "Hato needs Python's GObject library, GTK 4 and libadwaita 1.5 or later. Install these first, then run this again:"
    echo "  Fedora:         sudo dnf install python3-gobject gtk4 libadwaita"
    echo "  Arch:           sudo pacman -S python-gobject gtk4 libadwaita"
    echo "  openSUSE:       sudo zypper install python3-gobject typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1"
    echo "  Debian, Ubuntu: use the .deb instead"
    exit 1
fi
mkdir -p "$app" "$(dirname "$launcher")" "$(dirname "$entry")" "$(dirname "$icon")"
for n in "${names[@]}"; do install -m 644 "$here/app/$n" "$app/$n"; done
printf '#!/bin/sh\nexec /usr/bin/python3 "%s/hato.py" "$@"\n' "$app" > "$launcher"; chmod 755 "$launcher"
sed "s|^Exec=.*|Exec=\"$launcher\"|" "$here/desktop/$id.desktop" > "$entry"
install -m 644 "$here/desktop/$id.png" "$icon"
echo "Hato is installed. Open it from your applications, or run $launcher."
