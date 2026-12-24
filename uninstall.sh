#!/usr/bin/env bash
# Remove Flip Clock. Your settings in ~/.config/flipclock are kept unless you pass --purge.
set -euo pipefail
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/flipclock"
pkill -f "^python3 ($DEST/flipclock.py|$HOME/.local/bin/flipclock)( |$)" 2>/dev/null || true
rm -rf "$DEST"
rm -f "$HOME/.local/bin/flipclock" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/flipclock.desktop" \
      "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/flipclock.desktop"
[[ "${1:-}" == "--purge" ]] && rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/flipclock"
echo "Flip Clock removed."
