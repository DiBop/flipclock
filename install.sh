#!/usr/bin/env bash
# Install Flip Clock for the current user. Usage: ./install.sh [--autostart]
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/flipclock"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

python3 - <<'PY' || { echo "Missing dependencies. On Debian/Ubuntu/Mint run:
  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0"; exit 1; }
import sys, zoneinfo
assert sys.version_info >= (3, 9)
import gi; gi.require_version("Gtk", "3.0"); gi.require_foreign("cairo")
from gi.repository import Gtk
PY

mkdir -p "$DEST" "$BIN" "$APPS"
install -m 644 "$SRC/clockcore.py" "$DEST/"
install -m 755 "$SRC/flipclock.py" "$DEST/"
ln -sf "$DEST/flipclock.py" "$BIN/flipclock"

desktop() {
cat <<DESK
[Desktop Entry]
Type=Application
Name=Flip Clock
Comment=Floating flip-card world clock
Exec=$DEST/flipclock.py
Icon=preferences-system-time
Terminal=false
Categories=Utility;Clock;
StartupNotify=false
DESK
}
desktop > "$APPS/flipclock.desktop"
if [[ "${1:-}" == "--autostart" ]]; then
  mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
  desktop > "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/flipclock.desktop"
  echo "Autostart enabled."
fi
echo "Installed. Launch 'Flip Clock' from your app menu, or run: flipclock"
