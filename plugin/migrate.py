"""One-time takeover of the data of this plugin's old id.

Before 0.4.0 the plugin was called "Snippet Terminals" (id
``snippet-terminals``). sshPilot keeps data per plugin id, so the renamed
plugin would start empty. This copies the snippet file and moves the stored
sudo passwords over, once. Remove in a later version.
"""

from __future__ import annotations

import os
import shutil
from typing import Callable, Iterable

OLD_ID = "snippet-terminals"
DONE_KEY = "migrated_from_snippet_terminals"


def copy_snippets(data_dir: str) -> bool:
    """Copy the old snippets.json if the new id has none yet (no GTK, no daemon)."""
    old = os.path.join(os.path.dirname(data_dir.rstrip(os.sep)), OLD_ID, "snippets.json")
    new = os.path.join(data_dir, "snippets.json")
    if os.path.exists(new) or not os.path.isfile(old):
        return False
    os.makedirs(data_dir, exist_ok=True)
    shutil.copy2(old, new)
    return True


def move_passwords(ctx, nicknames: Iterable[str], keys_for: Callable[[str], str],
                   default_key: str, log: Callable[[str], None]) -> int:
    """Move the old id's sudo passwords to this id. Blocking (keyring)."""
    try:
        if ctx.settings.get(DONE_KEY, False):
            return 0
    except Exception:  # noqa: BLE001 — settings not up: try again next start
        return 0
    client = ctx.daemon_client()
    if client is None or not hasattr(client, "get_plugin_secret"):
        return 0
    moved = 0
    for key in [default_key] + [keys_for(n) for n in nicknames]:
        try:
            value = client.get_plugin_secret(OLD_ID, key)
            if not value:
                continue
            if not ctx.secrets.get(key):
                ctx.secrets.set(key, value)
                moved += 1
            client.delete_plugin_secret(OLD_ID, key)
        except Exception as exc:  # noqa: BLE001
            log(f"Übernahme von {key!r} fehlgeschlagen: {exc!r}")
        finally:
            value = None
    ctx.settings.set(DONE_KEY, True)
    if moved:
        log(f"{moved} sudo-Passwort(e) aus „Snippet Terminals“ übernommen")
    return moved
