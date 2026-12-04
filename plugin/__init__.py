"""Terminal Helper — sudo password help and multi-host snippets for sshPilot.

* sudo: right-click a host to copy or set its sudo password; when a tab asks
  for it, a confirmation offers to type it (every SSH tab, or only snippet
  tabs — see the settings behind the gear in Preferences ▸ Plugins).
* Snippets: a { } button in the view rail (left edge) shows the list in the
  sidebar; also under Tools ▸ Snippets. ▶ opens one tab per host and runs the
  command there.

Diagnostics go to ``<plugin data dir>/debug.log`` (never a password).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional

from sshpilot.plugins.api import Events, PluginContext, SshPilotPlugin

from . import migrate, tabprompt
from .i18n import t
from .runner import SnippetRun
from .store import SnippetStore
from .tabwatch import AllTabsSudo

logger = logging.getLogger(__name__)

DEFAULT_KEY = "sudo:*default*"
CLIPBOARD_CLEAR_SECONDS = 30
ICON_KEY = "dialog-password-symbolic"
ICON_SNIPPETS = "terminal-helper-snippets-symbolic"      # plugin/icons/
ICON_SETTINGS = "preferences-system-symbolic"
TAB_GAP_SECONDS = 0  # all tabs at once; each finds its session by host name
DEFAULTS = {"sudo_all_tabs": True, "snippets": True, "own_passwords": False}


def secret_key(nickname: str) -> str:
    return f"sudo:{nickname}"


class Plugin(SshPilotPlugin):
    def activate(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self._log_lock = threading.Lock()
        self.runs = {}                      # snippet id -> SnippetRun
        self._run_listeners = []
        self.rail = None
        self.store = None
        self.tabs = None
        self._set_action_added = False
        if getattr(ctx, "ui", None) is None:
            return
        try:
            if migrate.copy_snippets(ctx.data_dir):
                self.log("Snippets aus „Snippet Terminals“ übernommen")
        except OSError as exc:
            self.log(f"Snippets nicht übernommen: {exc!r}")
        self.store = SnippetStore(os.path.join(ctx.data_dir, "snippets.json"))
        self.tabs = AllTabsSudo(ctx, lookup=self._lookup_with_source,
                                ask=self.ask_sudo, log=self.log,
                                on_status=self._run_status)
        ctx.ui.register_connection_action(
            "sudo-copy", t("sudo-Passwort kopieren"), ICON_KEY, self._copy_password)
        self._set_action_added = False
        # First page = what the gear in Preferences ▸ Plugins opens.
        ctx.ui.register_page("settings", t("Terminal Helper – Einstellungen"),
                             ICON_SETTINGS, self._make_settings, add_menu_item=False)
        ctx.events.subscribe(Events.APP_STARTED, self._on_app_started)
        ctx.events.subscribe(Events.CONNECTION_DELETED, self._on_connection_deleted)
        ctx.events.subscribe(Events.SESSION_OPENED, self.tabs.on_session_opened)
        ctx.events.subscribe(Events.SESSION_CLOSED, self.tabs.on_session_closed)
        ctx.events.subscribe(Events.APP_SHUTDOWN, lambda _p=None: self._stop_all())
        self.log("Plugin aktiviert")

    def deactivate(self) -> None:
        self._stop_all()
        self.log("Plugin deaktiviert")

    def _stop_all(self) -> None:
        """Stop opening tabs and watching for sudo (tabs stay open)."""
        for run in list(self.runs.values()):
            run.stop()
        if self.tabs is not None:
            self.tabs.stop_all()

    # --- settings ---------------------------------------------------------------
    def setting(self, key: str, default=None):
        try:
            value = self.ctx.settings.get(key, DEFAULTS.get(key, default))
        except Exception:  # noqa: BLE001 — backend not up yet
            value = DEFAULTS.get(key, default)
        return value

    def set_setting(self, key: str, value) -> None:
        try:
            self.ctx.settings.set(key, value)
        except Exception as exc:  # noqa: BLE001
            self.log(f"Einstellung {key} nicht gespeichert: {exc!r}")

    def set_own_passwords(self, enabled: bool) -> None:
        """Own sudo passwords: lookup changes at once; the right-click entry
        appears at once, but only disappears after a restart."""
        self.set_setting("own_passwords", bool(enabled))
        if enabled:
            self._add_set_action()

    def _add_set_action(self) -> None:
        if self._set_action_added:
            return
        try:
            self.ctx.ui.register_connection_action(
                "sudo-set", t("sudo-Passwort festlegen…"), ICON_KEY, self._edit_password)
            self._set_action_added = True
        except Exception as exc:  # noqa: BLE001
            self.log(f"Menüeintrag nicht angelegt: {exc!r}")

    def set_sudo_all_tabs(self, enabled: bool) -> None:
        self.set_setting("sudo_all_tabs", bool(enabled))
        self.tabs.set_enabled(bool(enabled))

    # --- app wiring ---------------------------------------------------------
    def _on_app_started(self, _payload=None) -> None:
        self._add_icon_path()
        threading.Thread(target=self._take_over_passwords, daemon=True).start()
        self.tabs.set_enabled(bool(self.setting("sudo_all_tabs")))
        if self.setting("own_passwords"):
            self._add_set_action()
        if not self.setting("snippets"):
            self.log("Snippets ausgeschaltet")
            return
        self.ctx.ui.register_page("snippets", "Snippets", ICON_SNIPPETS,
                                  self._make_panel)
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

    def _take_over_passwords(self) -> None:
        try:
            nicknames = [c.nickname for c in self.ctx.list_connections()]
            migrate.move_passwords(self.ctx, nicknames, secret_key, DEFAULT_KEY, self.log)
        except Exception as exc:  # noqa: BLE001
            self.log(f"Passwort-Übernahme: {exc!r}")

    def _make_settings(self):
        from .ui import SettingsPage
        return SettingsPage(self)

    def _add_icon_path(self) -> None:
        """Make plugin/icons/*.svg findable by icon name (recoloured as symbolic)."""
        try:
            from gi.repository import Gdk, Gtk
            display = Gdk.Display.get_default()
            if display is not None:
                Gtk.IconTheme.get_for_display(display).add_search_path(
                    os.path.join(os.path.dirname(__file__), "icons"))
        except Exception as exc:  # noqa: BLE001
            self.log(f"Symbol nicht geladen: {exc!r}")

    def _on_connection_deleted(self, info) -> None:
        nickname = getattr(info, "nickname", "")
        if nickname and self.store is not None:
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
            on_status=self._run_status,
            # The all-tabs helper already watches every tab.
            watch_sudo=not (self.tabs and self.tabs.enabled))
        self.runs[snippet.id] = run
        run.start()
        self._runs_changed()
        self.ctx.ui.notify(t("„{name}“ läuft auf {count} Host(s)",
                             name=snippet.name, count=len(snippet.hosts)))

    def stop_snippet(self, snippet) -> None:
        run = self.runs.get(snippet.id)
        if run is not None:
            run.stop()
            self.ctx.ui.notify(t("„{name}“ gestoppt – offene Tabs bleiben", name=snippet.name))

    def _run_status(self, host: str, message: str) -> None:
        # Only what needs attention; "eingegeben" is visible in the tab itself.
        quiet = ("sudo-Passwort eingegeben", "geöffnet (kein sudo-Passwort hinterlegt)")
        if message in quiet:
            return
        self.ctx.ui.notify(f"{host}: {t(message)}")

    # --- logging ----------------------------------------------------------
    def log(self, message: str) -> None:
        logger.info("terminal-helper: %s", message)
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
        the SSH password SSH Pilot stores for the host, else the default.
        Own and default passwords only count with the "own_passwords" setting."""
        own = bool(self.setting("own_passwords"))
        pw = self.ctx.secrets.get(secret_key(nickname)) if own else None
        if pw:
            return pw, "eigenes sudo-Passwort"
        try:
            pw = self._ssh_pilot_password(nickname)
        except Exception as exc:  # noqa: BLE001
            self.log(f"[{nickname}] SSH-Passwort nicht lesbar: {exc!r}")
            pw = None
        if pw:
            return pw, "SSH-Passwort aus SSH Pilot"
        if not own:
            return None, None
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
                self.ctx.ui.notify(t("Schlüsselbund nicht erreichbar: {error}", error=error))
                return
            if not found or not found[0]:
                self._edit_password(nickname)
                return
            pw, source = found
            self._set_clipboard(pw)
            self.ctx.ui.notify(t("{host}: {source} kopiert (wird nach {seconds} s gelöscht)",
                                 host=nickname, source=t(source),
                                 seconds=CLIPBOARD_CLEAR_SECONDS))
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
                self.ctx.ui.notify(t("Schlüsselbund nicht erreichbar: {error}", error=error))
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
            body = t("Für {host} ist ein eigenes Passwort gespeichert.", host=nickname)
        elif has_default:
            body = t("{host} nutzt bisher das Standard-Passwort.", host=nickname)
        else:
            body = t("Für {host} ist noch kein Passwort gespeichert.", host=nickname)
        dialog = Adw.AlertDialog(heading=t("sudo-Passwort"), body=body)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        rows.add_css_class("boxed-list")
        entry = Adw.PasswordEntryRow(title=t("Neues Passwort"))
        rows.append(entry)
        box.append(rows)
        as_default = Gtk.CheckButton(
            label=t("Als Standard für alle Hosts ohne eigenes Passwort"))
        box.append(as_default)
        dialog.set_extra_child(box)

        dialog.add_response("cancel", t("Abbrechen"))
        if has_own:
            dialog.add_response("delete", t("Löschen"))
            dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.add_response("save", t("Speichern"))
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
                saved = t("Standard-Passwort gespeichert") if as_default.get_active() \
                    else t("sudo-Passwort für {host} gespeichert", host=nickname)
                self._in_background(
                    lambda: self.ctx.secrets.set(key, pw),
                    lambda _v, err: self.ctx.ui.notify(
                        saved if err is None
                        else t("Speichern fehlgeschlagen: {error}", error=err)))
            elif response == "delete":
                self._in_background(
                    lambda: self.ctx.secrets.delete(secret_key(nickname)),
                    lambda _v, err: self.ctx.ui.notify(
                        t("sudo-Passwort für {host} gelöscht", host=nickname)
                        if err is None
                        else t("Löschen fehlgeschlagen: {error}", error=err)))

        dialog.connect("response", on_response)
        from gi.repository import Gio
        app = Gio.Application.get_default()
        parent = app.get_active_window() if app is not None else None
        dialog.present(parent)

    # --- confirmation before typing ------------------------------------------
    def ask_sudo(self, label: str, on_decision, session_id: Optional[str] = None):
        """Called from a worker thread: show the confirmation on the UI thread
        (inside the tab if possible, else as a dialog) and return a function
        that closes it (see ``runner.SudoWatch``)."""
        ready = threading.Event()
        holder = {}

        def show():
            try:
                holder["close"] = (self._show_in_tab(session_id, label, on_decision)
                                   or self._show_sudo_confirm(label, on_decision))
            except Exception as exc:  # noqa: BLE001
                self.log(f"Nachfrage nicht anzeigbar: {exc!r}")
                on_decision("cancel")
            finally:
                ready.set()

        self.ctx.run_on_ui_thread(show)
        ready.wait(5)
        close = holder.get("close") or (lambda: None)
        return lambda: self.ctx.run_on_ui_thread(close)

    def _show_in_tab(self, session_id, label: str, on_decision):
        if not session_id:
            return None
        try:
            ref = getattr(self.ctx._host, "_terminal_widgets", {}).get(session_id)
            widget = ref() if ref is not None else None
            if widget is None:
                return None
            return tabprompt.show(widget, label, on_decision)
        except Exception as exc:  # noqa: BLE001 — fall back to the dialog
            self.log(f"[{label}] Nachfrage im Tab nicht möglich: {exc!r}")
            return None

    def _show_sudo_confirm(self, label: str, on_decision):
        import gi
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gio

        dialog = Adw.AlertDialog(
            heading=t("sudo-Passwort eingeben?"),
            body=t("Der Tab „{label}“ fragt nach dem sudo-Passwort.", label=label))
        dialog.add_response("cancel", t("Abbrechen"))
        dialog.add_response("type", t("Nur eintippen"))
        dialog.add_response("enter", t("Eingeben"))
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
