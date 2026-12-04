"""GTK widgets: the snippet list (sidebar panel / Tools page) and the editor.

Only imported inside the running app (needs Gtk 4 + libadwaita)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk, Pango  # noqa: E402

from .i18n import t  # noqa: E402
from .store import Snippet  # noqa: E402

ICON_PLAY = "media-playback-start-symbolic"
ICON_STOP = "media-playback-stop-symbolic"
ICON_EDIT = "document-edit-symbolic"
ICON_ADD = "list-add-symbolic"


def active_window():
    app = Gio.Application.get_default()
    return app.get_active_window() if app is not None else None


def _margins(widget, value: int) -> None:
    for fn in (widget.set_margin_top, widget.set_margin_bottom,
               widget.set_margin_start, widget.set_margin_end):
        fn(value)


class SnippetPanel(Gtk.Box):
    """The list of snippets with play / stop / edit per row.

    ``plugin`` supplies ``store``, ``runs`` (snippet id -> SnippetRun),
    ``run_snippet(snippet)``, ``stop_snippet(snippet)`` and ``connections()``.
    """

    def __init__(self, plugin, *, compact: bool = True) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.plugin = plugin
        self.set_vexpand(True)
        self.set_hexpand(True)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        _margins(header, 6)
        header.set_margin_start(12)
        title = Gtk.Label(label="Snippets", xalign=0, hexpand=True)
        title.add_css_class("heading")
        header.append(title)
        add = Gtk.Button(icon_name=ICON_ADD, tooltip_text=t("Neues Snippet"))
        add.add_css_class("flat")
        add.connect("clicked", lambda _b: self.edit(None))
        header.append(add)
        self.append(header)

        self.search = Gtk.SearchEntry(placeholder_text=t("Snippets durchsuchen"))
        self.search.set_margin_start(12)
        self.search.set_margin_end(12)
        self.search.set_margin_bottom(6)
        self.search.connect("search-changed", lambda _e: self.refresh())
        self.append(self.search)

        self.stack = Gtk.Stack()
        self.stack.set_vexpand(True)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("navigation-sidebar")
        self.list.connect("row-activated", self._on_row_activated)
        scrolled = Gtk.ScrolledWindow(vexpand=True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_child(self.list)
        self.stack.add_named(scrolled, "list")

        empty = Adw.StatusPage(
            icon_name="terminal-helper-snippets-symbolic", title=t("Noch keine Snippets"),
            description=t("Ein Snippet ist ein Befehl, der auf mehreren Hosts "
                          "gleichzeitig läuft – jeder in seinem eigenen Tab."))
        empty.add_css_class("compact")
        create = Gtk.Button(label=t("Snippet anlegen"), halign=Gtk.Align.CENTER)
        create.add_css_class("pill")
        create.add_css_class("suggested-action")
        create.connect("clicked", lambda _b: self.edit(None))
        empty.set_child(create)
        self.stack.add_named(empty, "empty")

        nothing = Adw.StatusPage(icon_name="system-search-symbolic",
                                 title=t("Nichts gefunden"))
        nothing.add_css_class("compact")
        self.stack.add_named(nothing, "nothing")
        self.append(self.stack)

        self._unsubscribe = plugin.store.subscribe(self.refresh)
        self._unsubscribe_runs = plugin.subscribe_runs(self.refresh)
        self.connect("destroy", self._on_destroy)
        self.refresh()

    def _on_destroy(self, *_a) -> None:
        self._unsubscribe()
        self._unsubscribe_runs()

    # --- list -----------------------------------------------------------------
    def refresh(self) -> None:
        while (row := self.list.get_first_child()) is not None:
            self.list.remove(row)
        snippets = self.plugin.store.search(self.search.get_text())
        for snippet in snippets:
            self.list.append(self._row(snippet))
        if snippets:
            self.stack.set_visible_child_name("list")
        elif self.search.get_text().strip():
            self.stack.set_visible_child_name("nothing")
        else:
            self.stack.set_visible_child_name("empty")

    def _row(self, snippet: Snippet) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow(activatable=True)
        row.snippet_id = snippet.id
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        _margins(box, 4)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        name = Gtk.Label(label=snippet.name, xalign=0,
                         ellipsize=Pango.EllipsizeMode.END)
        name.add_css_class("heading")
        text.append(name)
        first = snippet.command.strip().splitlines()[0] if snippet.command.strip() else ""
        more = " …" if len(snippet.command.strip().splitlines()) > 1 else ""
        command = Gtk.Label(label=first + more, xalign=0,
                            ellipsize=Pango.EllipsizeMode.END)
        command.add_css_class("monospace")
        command.add_css_class("caption")
        text.append(command)
        hosts = Gtk.Label(label=snippet.summary(), xalign=0,
                          ellipsize=Pango.EllipsizeMode.END)
        hosts.add_css_class("dim-label")
        hosts.add_css_class("caption")
        text.append(hosts)
        row.set_tooltip_text(snippet.command)
        box.append(text)

        running = self.plugin.is_running(snippet)
        play = Gtk.Button(icon_name=ICON_STOP if running else ICON_PLAY,
                          valign=Gtk.Align.CENTER)
        play.set_tooltip_text(t("Stoppen") if running else
                              t("Auf {count} Host(s) ausführen", count=len(snippet.hosts)))
        play.add_css_class("flat")
        play.add_css_class("circular")
        if not running:
            play.add_css_class("accent")
        play.set_sensitive(running or bool(snippet.hosts))
        play.connect("clicked", lambda _b, s=snippet: (
            self.plugin.stop_snippet(s) if self.plugin.is_running(s)
            else self.plugin.run_snippet(s)))
        box.append(play)

        edit = Gtk.Button(icon_name=ICON_EDIT, valign=Gtk.Align.CENTER,
                          tooltip_text=t("Bearbeiten"))
        edit.add_css_class("flat")
        edit.add_css_class("circular")
        edit.connect("clicked", lambda _b, s=snippet: self.edit(s))
        box.append(edit)

        row.set_child(box)
        return row

    def _on_row_activated(self, _list, row) -> None:
        snippet = self.plugin.store.get(getattr(row, "snippet_id", ""))
        if snippet is not None:
            self.edit(snippet)

    def edit(self, snippet) -> None:
        SnippetEditor(self.plugin, snippet).present(self.get_root() or active_window())


class SnippetEditor(Adw.Dialog):
    """Create or change one snippet: name, command, hosts, sudo."""

    def __init__(self, plugin, snippet=None) -> None:
        super().__init__(title=t("Snippet bearbeiten") if snippet else t("Neues Snippet"),
                         content_width=560, content_height=680)
        self.plugin = plugin
        self.snippet = snippet
        self.checks = {}

        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False,
                               show_end_title_buttons=False)
        cancel = Gtk.Button(label=t("Abbrechen"))
        cancel.connect("clicked", lambda _b: self.close())
        header.pack_start(cancel)
        self.save_button = Gtk.Button(label=t("Speichern"))
        self.save_button.add_css_class("suggested-action")
        self.save_button.connect("clicked", lambda _b: self._save())
        header.pack_end(self.save_button)
        view.add_top_bar(header)

        page = Adw.PreferencesPage()

        basics = Adw.PreferencesGroup()
        self.name = Adw.EntryRow(title="Name")
        self.name.set_text(snippet.name if snippet else "")
        self.name.connect("changed", lambda _e: self._validate())
        basics.add(self.name)
        page.add(basics)

        command_group = Adw.PreferencesGroup(
            title=t("Befehl"),
            description=t("Läuft auf jedem Host in einem eigenen Tab. "
                          "Danach bleibt der Tab eine normale Shell."))
        self.command = Gtk.TextView(monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                    top_margin=10, bottom_margin=10,
                                    left_margin=12, right_margin=12,
                                    accepts_tab=False)
        self.command.get_buffer().set_text(snippet.command if snippet else "")
        self.command.get_buffer().connect("changed", lambda _b: self._validate())
        frame = Gtk.Frame()
        frame.add_css_class("view")
        scroller = Gtk.ScrolledWindow(min_content_height=110, max_content_height=260,
                                      propagate_natural_height=True)
        scroller.set_child(self.command)
        frame.set_child(scroller)
        command_group.add(frame)
        page.add(command_group)

        options = Adw.PreferencesGroup()
        self.sudo = Adw.SwitchRow(
            title=t("sudo-Passwort anbieten"),
            subtitle=t("Fragt ein Host nach dem sudo-Passwort, erscheint die Nachfrage"))
        self.sudo.set_active(snippet.sudo if snippet else True)
        options.add(self.sudo)
        page.add(options)

        hosts_group = Adw.PreferencesGroup(title="Hosts")
        buttons = Gtk.Box(spacing=6)
        for label, value in ((t("Alle"), True), (t("Keine"), False)):
            b = Gtk.Button(label=label)
            b.add_css_class("flat")
            b.connect("clicked", lambda _b, v=value: self._check_all(v))
            buttons.append(b)
        hosts_group.set_header_suffix(buttons)
        chosen = set(snippet.hosts) if snippet else set()
        connections = plugin.connections()
        known = {c.nickname for c in connections}
        for conn in connections:
            hosts_group.add(self._host_row(conn.nickname,
                                           f"{conn.username}@{conn.host}" if conn.username
                                           else conn.host,
                                           conn.nickname in chosen))
        for missing in sorted(chosen - known):
            hosts_group.add(self._host_row(missing, t("Verbindung gibt es nicht mehr"), True))
        if not connections and not chosen:
            hosts_group.set_description(t("Keine SSH-Verbindungen gefunden."))
        page.add(hosts_group)

        if snippet is not None:
            danger = Adw.PreferencesGroup()
            delete = Gtk.Button(label=t("Snippet löschen"), halign=Gtk.Align.CENTER)
            delete.add_css_class("destructive-action")
            delete.add_css_class("pill")
            delete.connect("clicked", lambda _b: self._confirm_delete())
            danger.add(delete)
            page.add(danger)

        view.set_content(page)
        self.set_child(view)
        self._validate()
        GLib.idle_add(lambda: (self.name.grab_focus(), False)[1])

    def _host_row(self, nickname: str, subtitle: str, active: bool):
        row = Adw.ActionRow(title=nickname, subtitle=subtitle, use_markup=False)
        check = Gtk.CheckButton(active=active, valign=Gtk.Align.CENTER)
        check.connect("toggled", lambda _c: self._validate())
        row.add_prefix(check)
        row.set_activatable_widget(check)
        self.checks[nickname] = check
        return row

    def _check_all(self, value: bool) -> None:
        for check in self.checks.values():
            check.set_active(value)

    def _command_text(self) -> str:
        buf = self.command.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

    def _hosts(self):
        return [n for n, c in self.checks.items() if c.get_active()]

    def _validate(self) -> None:
        ok = bool(self.name.get_text().strip() and self._command_text().strip()
                  and self._hosts())
        self.save_button.set_sensitive(ok)

    def _save(self) -> None:
        data = Snippet(name=self.name.get_text().strip(),
                       command=self._command_text().rstrip("\n"),
                       hosts=self._hosts(), sudo=self.sudo.get_active())
        if self.snippet is not None:
            data.id = self.snippet.id
        self.plugin.store.put(data)
        self.close()

    def _confirm_delete(self) -> None:
        alert = Adw.AlertDialog(heading=t("Snippet löschen?"),
                                body=t("„{name}“ wird gelöscht.", name=self.snippet.name))
        alert.add_response("cancel", t("Abbrechen"))
        alert.add_response("delete", t("Löschen"))
        alert.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        alert.set_close_response("cancel")

        def on_response(_d, response):
            if response == "delete":
                self.plugin.store.delete(self.snippet.id)
                self.close()
        alert.connect("response", on_response)
        alert.present(self)


class SettingsPage(Gtk.ScrolledWindow):
    """Terminal Helper's settings (the gear in Preferences ▸ Plugins)."""

    def __init__(self, plugin) -> None:
        super().__init__(vexpand=True, hexpand=True)
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        page = Adw.PreferencesPage()

        features = Adw.PreferencesGroup(title=t("Funktionen"))
        sudo = Adw.SwitchRow(
            title=t("sudo-Hilfe in allen Tabs"),
            subtitle=t("Erkennt die sudo-Abfrage in jedem SSH-Tab und bietet das "
                       "Passwort nach Nachfrage an. Wirkt sofort."))
        sudo.set_active(plugin.setting("sudo_all_tabs", True))
        sudo.connect("notify::active",
                     lambda row, _p: plugin.set_sudo_all_tabs(row.get_active()))
        features.add(sudo)
        snippets = Adw.SwitchRow(
            title=t("Snippets"),
            subtitle=t("Knopf { } in der linken Leiste und Tools ▸ Snippets. "
                       "Wirkt nach einem Neustart."))
        snippets.set_active(plugin.setting("snippets", True))
        snippets.connect("notify::active",
                         lambda row, _p: plugin.set_setting("snippets", row.get_active()))
        features.add(snippets)
        page.add(features)

        passwords = Adw.PreferencesGroup(
            title=t("sudo-Passwort"),
            description=t("Genommen wird das SSH-Passwort, das SSH Pilot für den Host "
                          "gespeichert hat. Eingetippt wird erst nach deiner "
                          "Bestätigung; per Rechtsklick auf einen Host lässt es sich "
                          "kopieren."))
        own = Adw.SwitchRow(
            title=t("Eigene sudo-Passwörter"),
            subtitle=t("Für Hosts, deren sudo-Passwort ein anderes ist: Rechtsklick ▸ "
                       "„sudo-Passwort festlegen…“, auch als Standard für alle Hosts. "
                       "Hat dann Vorrang vor dem SSH-Passwort. Ausblenden des "
                       "Menüeintrags wirkt nach einem Neustart."))
        own.set_active(plugin.setting("own_passwords", False))
        own.connect("notify::active",
                    lambda row, _p: plugin.set_own_passwords(row.get_active()))
        passwords.add(own)
        page.add(passwords)
        self.set_child(page)
