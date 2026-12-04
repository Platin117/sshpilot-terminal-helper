"""The sudo confirmation inside the terminal tab that asks for it.

A small bar floats at the top of the tab, so several tabs can ask at once,
every question sits in its own tab and the rest of the window stays usable.
The tab gets sshPilot's attention mark until the question is answered.

Uses sshPilot internals (``TerminalWidget.overlay``, ``window.tab_view``);
if they are missing, ``show()`` returns None and the caller falls back to a
dialog. UI thread only.
"""

from __future__ import annotations

from typing import Callable, Optional

from .i18n import t

CSS_CLASS = "terminal-helper-prompt"
CSS = f"""
.{CSS_CLASS} {{
  padding: 10px 12px;
  border-radius: 12px;
}}
"""
_css_done = set()


def _install_css(widget) -> None:
    from gi.repository import Gtk

    display = widget.get_display()
    if display is None or id(display) in _css_done:
        return
    provider = Gtk.CssProvider()
    provider.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done.add(id(display))


def _tab_page(widget):
    """The Adw.TabPage holding ``widget``, in the main or a detached window."""
    root = widget.get_root()
    tab_view = getattr(root, "tab_view", None)
    if tab_view is None:
        return None
    pages = tab_view.get_pages()
    for i in range(pages.get_n_items()):
        page = pages.get_item(i)
        child = page.get_child()
        if child is widget or widget.is_ancestor(child):
            return page
    return None


def _focus_terminal(widget) -> None:
    for name in ("vte", "terminal"):
        inner = getattr(widget, name, None)
        if inner is not None and hasattr(inner, "grab_focus"):
            inner.grab_focus()
            return
    widget.grab_focus()


def show(widget, label: str, on_decision: Callable[[str], None]) -> Optional[Callable[[], None]]:
    """Put the question into ``widget``'s tab. Returns a close function, or
    None if the tab has no place for it."""
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    overlay = getattr(widget, "overlay", None)
    if not isinstance(overlay, Gtk.Overlay):
        return None
    _install_css(widget)

    bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    bar.add_css_class("osd")
    bar.add_css_class(CSS_CLASS)
    bar.set_halign(Gtk.Align.CENTER)
    bar.set_valign(Gtk.Align.START)
    bar.set_margin_top(12)

    text = Gtk.Label(label=t("sudo-Passwort für „{label}“ eingeben?", label=label))
    text.add_css_class("heading")
    text.set_margin_end(8)
    bar.append(text)

    page = None
    try:
        page = _tab_page(widget)
        if page is not None:
            page.set_needs_attention(True)
    except Exception:  # noqa: BLE001 — the mark is only a nicety
        page = None

    state = {"open": True}

    def close() -> None:
        if not state["open"]:
            return
        state["open"] = False
        if page is not None:
            try:
                page.set_needs_attention(False)
            except Exception:  # noqa: BLE001
                pass
        if bar.get_parent() is overlay:
            overlay.remove_overlay(bar)

    def answer(response: str) -> None:
        if not state["open"]:
            return
        close()
        _focus_terminal(widget)
        on_decision(response)

    for response, title, style in (("cancel", "Abbrechen", None),
                                   ("type", "Nur eintippen", None),
                                   ("enter", "Eingeben", "suggested-action")):
        button = Gtk.Button(label=t(title))
        if style:
            button.add_css_class(style)
        button.connect("clicked", lambda _b, r=response: answer(r))
        bar.append(button)

    overlay.add_overlay(bar)
    return close
