#!/usr/bin/env bash
# Build the release assets sshPilot's plugin registry expects:
#   dist/terminal-helper.zip         (plugin.json at the archive root)
#   dist/terminal-helper.zip.sha256  (its SHA-256)
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
rm -rf "$root/dist" && mkdir -p "$root/dist"
python3 - "$root/plugin" "$root/dist/terminal-helper.zip" <<'PY'
import os, sys, zipfile
src, out = sys.argv[1], sys.argv[2]
files = sorted(
    os.path.relpath(os.path.join(d, f), src)
    for d, dirs, names in os.walk(src)
    for f in names
    if "__pycache__" not in d and not f.endswith(".pyc"))
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
    for rel in files:
        # Fixed time and mode: the same sources always give the same archive.
        info = zipfile.ZipInfo(rel.replace(os.sep, "/"), date_time=(2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        with open(os.path.join(src, rel), "rb") as fh:
            zf.writestr(info, fh.read())
print("\n".join(files))
PY
cd "$root/dist"
sha256sum terminal-helper.zip > terminal-helper.zip.sha256
cat terminal-helper.zip.sha256
