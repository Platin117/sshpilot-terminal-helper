#!/usr/bin/env bash
# Copy the plugin into sshPilot's user plugin directory (Flatpak or native).
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd)/plugin"
if flatpak info io.github.mfat.sshpilot >/dev/null 2>&1; then
  dest="$HOME/.var/app/io.github.mfat.sshpilot/data/sshpilot/plugins/terminal-helper"
else
  dest="${XDG_DATA_HOME:-$HOME/.local/share}/sshpilot/plugins/terminal-helper"
fi
mkdir -p "$dest/icons"
cp "$src"/plugin.json "$src"/*.py "$dest"/
cp "$src"/icons/*.svg "$dest"/icons/
echo "Installed to: $dest"
echo "Restart sshPilot (first time: Preferences > Plugins > Terminal Helper, then restart again)."
