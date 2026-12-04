"""Snippet Terminals — sudo password per host and snippets on many hosts.

* Right-click a host: "sudo-Passwort kopieren", "sudo-Passwort festlegen…".
* Snippets: a button in the view rail (left edge) shows the list in the
  sidebar; also under Tools ▸ Snippets. ▶ opens one tab per host, runs the
  command there and offers the sudo password after a confirmation.

Diagnostics go to ``<plugin data dir>/debug.log`` (never the password).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional

from sshpilot.plugins.api import Events, PluginContext, SshPilotPlugin

from .runner import SnippetRun
from .store import SnippetStore

logger = logging.getLogger(__name__)

DEFAULT_KEY = "sudo:*default*"
CLIPBOARD_CLEAR_SECONDS = 30
ICON_KEY = "dialog-password-symbolic"
ICON_SNIPPETS = "view-list-bullet-symbolic"
TAB_GAP_SECONDS = 0.6


def secret_key(nickname: str) -> str:
    return f"sudo:{nickname}"


class Plugin(SshPilotPlugin):
    def activate(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self._log_lock = threading.Lock()
        self.runs = {}                      # snippet id -> SnippetRun
        self._run_listeners = []
        self.rail = None
        if getattr(ctx, "ui", None) is None:
            return
        self.store = SnippetStore(os.path.join(ctx.data_dir, "snippets.json"))
        ctx.ui.register_connection_action(
            "sudo-copy", "sudo-Passwort kopieren", ICON_KEY, self._copy_password)
        ctx.ui.register_connection_action(
            "sudo-set", "sudo-Passwort festlegen…", ICON_KEY, self._edit_password)
        ctx.ui.register_page("snippets", "Snippets", ICON_SNIPPETS,
                             self._make_panel)
        ctx.events.subscribe(Events.APP_STARTED, self._on_app_started)
        ctx.events.subscribe(Events.CONNECTION_DELETED, self._on_connection_deleted)
        self.log("Plugin aktiviert")

    def deactivate(self) -> None:
        for run in list(self.runs.values()):
            run.stop()
        self.log("Plugin deaktiviert")

    # --- app wiring ---------------------------------------------------------
    def _on_app_started(self, _payload=None) -> None:
        window = getattr(getattr(self.ctx, "_host", None), "_window", None)
        if window is None:
            self.log("Hauptfenster nicht gefunden – Snippets nur unter Tools")
            return
        try:
            from .rail import RailView
            rail = RailView(window, self._make_panel, self.log)
            if rail.install():
                self.rail = rail
        except Exception as exc:  # noqa: BLE001 — never break the app
            self.log(f"Linke Leiste: {exc!r}")

    def _on_connection_deleted(self, info) -> None:
        nickname = getattr(info, "nickname", "")
        if nickname:
            self.store.forget_host(nickname)

    def _make_panel(self):
        from .ui import SnippetPanel
        return SnippetPanel(self)

    def connections(self):
        return sorted((c for c in self.ctx.list_connections()
                       if (c.protocol or "ssh") == "ssh"),
                      key=lambda c: c.nickname.casefold())

    # --- snippet runs -------------------------------------------------------
    def subscribe_runs(self, callback):
        self._run_listeners.append(callback)
        return lambda: (self._run_listeners.remove(callback)
                        if callback in self._run_listeners else None)

    def _runs_changed(self) -> None:
        for snippet_id, run in list(self.runs.items()):
            if not run.launching:
                self.runs.pop(snippet_id, None)
        for callback in list(self._run_listeners):
            try:
                callback()
            except Exception:  # noqa: BLE001
                pass

    def is_running(self, snippet) -> bool:
        run = self.runs.get(snippet.id)
        return bool(run and run.launching)

    def run_snippet(self, snippet) -> None:
        if self.is_running(snippet) or not snippet.hosts:
            return
        run = SnippetRun(
            self.ctx, snippet, lookup=self._lookup_with_source, ask=self.ask_sudo,
            log=self.log, gap=TAB_GAP_SECONDS, on_change=self._runs_changed,
            on_status=self._run_status)
        self.runs[snippet.id] = run
        run.start()
        self._runs_changed()
        self.ctx.ui.notify(f"„{snippet.name}“ läuft auf {len(snippet.hosts)} Host(s)")

    def stop_snippet(self, snippet) -> None:
        run = self.runs.get(snippet.id)
        if run is not None:
            run.stop()
            self.ctx.ui.notify(f"„{snippet.name}“ gestoppt – offene Tabs bleiben")

    def _run_status(self, host: str, message: str) -> None:
        # Only what needs attention; "eingegeben" is visible in the tab itself.
        quiet = ("sudo-Passwort eingegeben", "geöffnet (kein sudo-Passwort hinterlegt)")
        if message in quiet:
            return
        self.ctx.ui.notify(f"{host}: {message}")

    # --- logging ----------------------------------------------------------
    def log(self, message: str) -> None:
        logger.info("snippet-terminals: %s", message)
        try:
            path = os.path.join(self.ctx.data_dir, "debug.log")
            with self._log_lock, open(path, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except Exception:  # noqa: BLE001
            logger.debug("could not write debug.log", exc_info=True)

    # --- secrets (blocking: call off the UI thread) ------------------------
    def _lookup(self, nickname: str) -> Optional[str]:
        return self._lookup_with_source(nickname)[0]

    def _lookup_with_source(self, nickname: str):
        """(password, where it came from): the host's own sudo password, else
        the SSH password SSH Pilot stores for the host, else the default."""
        pw = self.ctx.secrets.get(secret_key(nickname))
        if pw:
            return pw, "eigenes sudo-Passwort"
        try:
            pw = self._ssh_pilot_password(nickname)
        except Exception as exc:  # noqa: BLE001
            self.log(f"[{nickname}] SSH-Passwort nicht lesbar: {exc!r}")
            pw = None
        if pw:
            return pw, "SSH-Passwort aus SSH Pilot"
        pw = self.ctx.secrets.get(DEFAULT_KEY)
        if pw:
            return pw, "Standard-Passwort"
        return None, None

    def _ssh_pilot_password(self, nickname: str) -> Optional[str]:
        """The login password SSH Pilot keeps for this connection, if any.

        Uses the daemon client's protected reveal (the one the connection
        editor's "show password" uses); not part of the stable plugin API."""
        client = self.ctx.daemon_client()
        if client is None or not hasattr(client, "reveal_connection_password"):
            return None
        conn = next((c for c in client.list_connections()
                     if getattr(c, "nickname", None) == nickname), None)
        if conn is None:
            return None
        has = getattr(client, "has_connection_password", None)
        if callable(has) and not has(conn.id):
            return None
        secret = client.reveal_connection_password(conn.id)
        try:
            return bytes(secret).decode("utf-8") or None
        finally:
            for i in range(len(secret)):
                secret[i] = 0

    def _in_background(self, work, done) -> None:
        def _worker():
            try:
                value = work()
                error = None
            except Exception as exc:  # noqa: BLE001
                value, error = None, exc
                self.log(f"Schlüsselbund-Fehler: {exc!r}")
            self.ctx.run_on_ui_thread(done, value, error)
        threading.Thread(target=_worker, daemon=True).start()

    # --- right-click: copy -------------------------------------------------
    def _copy_password(self, nickname: str) -> None:
        def done(found, error):
            if error is not None:
                self.ctx.ui.notify(f"Schlüsselbund nicht erreichbar: {error}")
                return
            if not found or not found[0]:
                self._edit_password(nickname)
                return
            pw, source = found
            self._set_clipboard(pw)
            self.ctx.ui.notify(
                f"{nickname}: {source} kopiert "
                f"(wird nach {CLIPBOARD_CLEAR_SECONDS} s gelöscht)")
        self._in_background(lambda: self._lookup_with_source(nickname), done)

    def _set_clipboard(self, text: str) -> None:
        from gi.repository import Gdk, GLib

        display = Gdk.Display.get_default()
        if display is None:
            return
        clipboard = display.get_clipboard()
        clipboard.set(text)

        def _clear():
            def _read(cb, result):
                try:
                    current = cb.read_text_finish(result)
                except Exception:  # noqa: BLE001
                    current = None
                if current == text:
                    cb.set("")
            clipboard.read_text_async(None, _read)
            return False
        GLib.timeout_add_seconds(CLIPBOARD_CLEAR_SECONDS, _clear)

    # --- right-click: set --------------------------------------------------
    def _edit_password(self, nickname: str) -> None:
        def done(state, error):
            if error is not None:
                self.ctx.ui.notify(f"Schlüsselbund nicht erreichbar: {error}")
                return
            own, default = state
            self._show_password_dialog(nickname, has_own=bool(own),
                                       has_default=bool(default))
        self._in_background(
            lambda: (self.ctx.secrets.get(secret_key(nickname)),
                     self.ctx.secrets.get(DEFAULT_KEY)),
            done)

    def _show_password_dialog(self, nickname: str, *, has_own: bool,
                              has_default: bool) -> None:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gtk

        if has_own:
            body = f"Für {nickname} ist ein eigenes Passwort gespeichert."
        elif has_default:
            body = f"{nickname} nutzt bisher das Standard-Passwort."
        else:
            body = f"Für {nickname} ist noch kein Passwort gespeichert."
        dialog = Adw.AlertDialog(heading="sudo-Passwort", body=body)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        rows.add_css_class("boxed-list")
        entry = Adw.PasswordEntryRow(title="Neues Passwort")
        rows.append(entry)
        box.append(rows)
        as_default = Gtk.CheckButton(
            label="Als Standard für alle Hosts ohne eigenes Passwort")
        box.append(as_default)
        dialog.set_extra_child(box)

        dialog.add_response("cancel", "Abbrechen")
        if has_own:
            dialog.add_response("delete", "Löschen")
            dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.add_response("save", "Speichern")
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")
        dialog.set_close_response("cancel")
        dialog.set_response_enabled("save", False)
        entry.connect("changed", lambda e: dialog.set_response_enabled(
            "save", bool(e.get_text())))
        entry.set_activates_default(True)

        def on_response(_dialog, response):
            if response == "save":
                pw = entry.get_text()
                key = DEFAULT_KEY if as_default.get_active() else secret_key(nickname)
                label = "Standard-Passwort" if as_default.get_active() \
                    else f"sudo-Passwort für {nickname}"
                self._in_background(
                    lambda: self.ctx.secrets.set(key, pw),
                    lambda _v, err: self.ctx.ui.notify(
                        f"{label} gespeichert" if err is None
                        else f"Speichern fehlgeschlagen: {err}"))
            elif response == "delete":
                self._in_background(
                    lambda: self.ctx.secrets.delete(secret_key(nickname)),
                    lambda _v, err: self.ctx.ui.notify(
                        f"sudo-Passwort für {nickname} gelöscht" if err is None
                        else f"Löschen fehlgeschlagen: {err}"))

        dialog.connect("response", on_response)
        from gi.repository import Gio
        app = Gio.Application.get_default()
        parent = app.get_active_window() if app is not None else None
        dialog.present(parent)

    # --- confirmation before typing ------------------------------------------
    def ask_sudo(self, label: str, on_decision):
        """Called from a worker thread: show the confirmation on the UI thread
        and return a function that closes it (see ``runner.SudoWatch``)."""
        ready = threading.Event()
        holder = {}

        def show():
            try:
                holder["close"] = self._show_sudo_confirm(label, on_decision)
            except Exception as exc:  # noqa: BLE001
                self.log(f"Nachfrage nicht anzeigbar: {exc!r}")
                on_decision("cancel")
            finally:
                ready.set()

        self.ctx.run_on_ui_thread(show)
        ready.wait(5)
        close = holder.get("close") or (lambda: None)
        return lambda: self.ctx.run_on_ui_thread(close)

    def _show_sudo_confirm(self, label: str, on_decision):
        import gi
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gio

        dialog = Adw.AlertDialog(
            heading="sudo-Passwort eingeben?",
            body=f"Der Tab „{label}“ fragt nach dem sudo-Passwort.")
        dialog.add_response("cancel", "Abbrechen")
        dialog.add_response("type", "Nur eintippen")
        dialog.add_response("enter", "Eingeben")
        dialog.set_response_appearance("enter", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("enter")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, response: on_decision(response))
        app = Gio.Application.get_default()
        parent = app.get_active_window() if app is not None else None
        dialog.present(parent)

        def close():
            try:
                dialog.force_close()
            except Exception:  # noqa: BLE001
                dialog.close()
        return close
