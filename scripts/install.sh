#!/usr/bin/env bash
# Copy the plugin into SSH Pilot's user plugin directory (Flatpak or native).
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd)"
if flatpak info io.github.mfat.sshpilot >/dev/null 2>&1; then
  dest="$HOME/.var/app/io.github.mfat.sshpilot/data/sshpilot/plugins/snippet-terminals"
else
  dest="${XDG_DATA_HOME:-$HOME/.local/share}/sshpilot/plugins/snippet-terminals"
fi
mkdir -p "$dest"
cp "$src"/plugin/plugin.json "$src"/plugin/*.py "$dest"/
echo "Installiert nach: $dest"
echo "SSH Pilot neu starten (beim ersten Mal: Einstellungen > Plugins > Snippet Terminals einschalten)."
