"""A third button in SSH Pilot's view rail (left edge) that shows the
snippet list in the sidebar, beside Connections and Configuration.

The rail has no plugin API: this reaches into the main window's widgets
(``view_rail``, ``_sidebar_view_stack``, ``_view_rail_buttons``). Every step
checks what it finds and gives up quietly when SSH Pilot looks different —
the snippets are still under Tools ▸ Snippets then.
"""

from __future__ import annotations

import logging

from gi.repository import Gtk

logger = logging.getLogger(__name__)

VIEW = "terminal-helper-snippets"
ICON = "terminal-helper-snippets-symbolic"          # plugin/icons/
# Widgets SSH Pilot hides for its Configuration view; they belong to the
# connection list, so they go for ours too.
_CONNECTION_WIDGETS = ("_sidebar_toolbar_clip", "search_button",
                       "_sidebar_add_button", "_sidebar_view_button")


class RailView:
    def __init__(self, window, make_panel, log) -> None:
        self.window = window
        self.make_panel = make_panel
        self.log = log
        self.button = None
        self.stack = None
        self._search_was_visible = False
        self._shown = False

    def install(self) -> bool:
        w = self.window
        rail = getattr(w, "view_rail", None)
        stack = getattr(w, "_sidebar_view_stack", None)
        buttons = getattr(w, "_view_rail_buttons", None)
        box = rail.get_child() if rail is not None else None
        if not isinstance(box, Gtk.Box) or stack is None or not buttons:
            self.log("Linke Leiste nicht gefunden – Snippets nur unter Tools")
            return False
        if stack.get_child_by_name(VIEW) is not None:
            return True                                    # already there

        # After the last view button (Configuration sits in an overlay).
        anchor = None
        for button in buttons.values():
            node = button
            while node is not None and node.get_parent() is not box:
                node = node.get_parent()
            if node is not None:
                anchor = node
        if anchor is None:
            self.log("Platz in der linken Leiste nicht gefunden")
            return False

        button = Gtk.Button(icon_name=ICON, tooltip_text="Snippets")
        button.add_css_class("flat")
        button.set_can_focus(False)
        button.update_property([Gtk.AccessibleProperty.LABEL], ["Snippets"])
        button.connect("clicked", lambda _b: self.show())
        box.insert_child_after(button, anchor)

        stack.add_named(self.make_panel(), VIEW)
        stack.connect("notify::visible-child-name", self._on_view_changed)
        self.button, self.stack = button, stack
        self.log("Knopf in der linken Leiste eingesetzt")
        return True

    # --- switching ------------------------------------------------------------
    def show(self) -> None:
        w, stack = self.window, self.stack
        if stack.get_visible_child_name() == VIEW:
            self._reveal_sidebar()
            return
        if stack.get_visible_child_name() != "connections":
            # Leave Configuration the way SSH Pilot does (keeps its draft).
            try:
                from sshpilot import sidebar_views
                sidebar_views.show_view(w, sidebar_views.CONNECTIONS)
            except Exception:  # noqa: BLE001
                logger.debug("could not leave the configuration view", exc_info=True)
        container = getattr(w, "search_container", None)
        self._search_was_visible = bool(container and container.get_visible())
        stack.set_visible_child_name(VIEW)
        self._reveal_sidebar()

    def _reveal_sidebar(self) -> None:
        w = self.window
        reveal = getattr(w, "_reveal_sidebar", None)
        if callable(reveal):
            reveal()
        elif not getattr(w, "_sidebar_visible", True):
            show = getattr(w, "_apply_sidebar_visible", None)
            if callable(show):
                show(True)

    def _on_view_changed(self, stack, _pspec) -> None:
        ours = stack.get_visible_child_name() == VIEW
        leaving = self._shown and not ours
        self._shown = ours
        if not ours and not leaving:
            return              # Connections <-> Configuration: SSH Pilot's own
        w = self.window
        for attr in _CONNECTION_WIDGETS:
            widget = getattr(w, attr, None)
            if widget is not None:
                widget.set_visible(not ours)
        container = getattr(w, "search_container", None)
        if container is not None:
            container.set_visible(False if ours else self._search_was_visible)
        if ours:
            self.button.add_css_class("current")
            for other in (getattr(w, "_view_rail_buttons", None) or {}).values():
                other.remove_css_class("current")
        else:
            self.button.remove_css_class("current")
