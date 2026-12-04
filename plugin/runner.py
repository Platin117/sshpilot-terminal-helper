"""Open a command in a new terminal tab and answer its sudo prompt.

Runs on a worker thread; every UI call is marshalled with
``ctx.run_on_ui_thread``. The password is never logged.

The tab's output is followed live through the daemon client's terminal
subscription (``ctx.daemon_client().subscribe_terminal``): no polling, and
``ctx.read_terminal`` is broken in sshPilot 6.5.5 anyway (its replay request
fails with ``after_sequence=None``).
"""

from __future__ import annotations

import codecs
import threading
import time
from typing import Callable, Optional

from .i18n import t
from .sudo_watch import SudoResponder, last_line

# How long we look for the new tab, and how long we keep watching it.
FIND_SESSION_SECONDS = 25.0
WATCH_SECONDS = 120.0


def keep_shell(command: str) -> str:
    """Run ``command``, then leave an interactive login shell in the tab."""
    return f'{command.rstrip().rstrip(";")}; exec "${{SHELL:-/bin/sh}}" -l'


def tab_sender(ctx, log: Callable[[str], None]):
    """A ``send(session_id, text)`` that types through the tab's own input.

    ``ctx.send_terminal`` opens a second input attachment at the daemon,
    which takes the keyboard away from the tab ("The terminal input was
    rejected"). The tab widget's ``feed_child_data`` uses the tab's own
    attachment instead, exactly like a keystroke. The widget is found through
    the plugin host's session registry — internal, so when it is not there
    nothing is typed (the user copies the password by right-click instead).
    """
    def send(session_id: str, text: str) -> bool:
        host = getattr(ctx, "_host", None)
        widgets = getattr(host, "_terminal_widgets", None) or {}
        ref = widgets.get(str(session_id))
        widget = ref() if callable(ref) else None
        if widget is None or not hasattr(widget, "feed_child_data"):
            # ctx.send_terminal would take the keyboard away from the tab;
            # better not type at all (right-click -> copy still works).
            log("Tab-Eingabe nicht gefunden – Passwort wird nicht eingetippt")
            return False

        done = threading.Event()
        result = {"ok": False}

        def _feed():
            try:
                if getattr(widget, "has_input_ownership", True) is False:
                    log("Tab hat gerade keine Tastatur-Hoheit")
                else:
                    widget.feed_child_data(text.encode("utf-8"))
                    result["ok"] = True
            except Exception as exc:  # noqa: BLE001
                log(f"Eintippen fehlgeschlagen: {exc!r}")
            finally:
                done.set()

        ctx.run_on_ui_thread(_feed)
        done.wait(5)
        return result["ok"]
    return send


class SudoWatch:
    """Follow one session's output and type the password at a sudo prompt.

    ``subscribe(session_id, on_output)`` must return an object with
    ``close()``; ``send(session_id, text)`` types into the session.

    ``ask(label, on_decision, session_id)`` (optional) shows the confirmation and returns
    a function that closes it again; ``on_decision`` gets ``"enter"``,
    ``"type"`` (type without Enter) or ``"cancel"``. Without ``ask`` the
    password is typed with Enter straight away.

    ``password`` is the password, or a function returning it (or None) that
    is called only when a prompt shows up — so a tab watched for hours does
    not hold a secret in memory. ``seconds=None`` watches until the tab
    closes; such a *persistent* watch also carries on after a wrong password.
    """

    def __init__(self, session_id: str, password, *, subscribe, send,
                 log: Callable[[str], None], label: str,
                 seconds: Optional[float] = WATCH_SECONDS,
                 ask: Optional[Callable] = None,
                 on_status: Optional[Callable[[str], None]] = None) -> None:
        self.session_id = session_id
        self.password = password
        self.subscribe = subscribe
        self.send = send
        self.log = log
        self.label = label
        self.seconds = seconds
        self.ask = ask
        self.on_status = on_status or (lambda _m: None)
        self.responder = SudoResponder()
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.stopped = threading.Event()
        self.closed = False

    # Called on the daemon client's reader thread: keep it short, never send.
    def _on_output(self, output) -> None:
        if getattr(output, "eof", False):
            self.closed = True
        data = getattr(output, "data", b"") or b""
        if data:
            with self.lock:
                self.responder.feed(self.decoder.decode(data))
        self.wake.set()

    def run(self) -> str:
        """Block until the watch ends; returns a short German status."""
        subscription = self.subscribe(self.session_id, self._on_output)
        persistent = self.seconds is None
        deadline = None if persistent else time.monotonic() + self.seconds
        try:
            while ((deadline is None or time.monotonic() < deadline)
                   and not self.stopped.is_set()):
                self.wake.wait(0.5)
                self.wake.clear()
                with self.lock:
                    answer = self.responder.should_answer()
                    gave_up = self.responder.gave_up
                    prompt = last_line(self.responder.buffer)[-80:]
                if answer:
                    self.log(f"[{self.label}] sudo-Abfrage erkannt: {prompt!r}")
                    password = self._password()
                    if not password:
                        self.log(f"[{self.label}] kein sudo-Passwort gespeichert")
                        with self.lock:
                            self.responder.mark_declined()
                        continue
                    decision = self._decide()
                    self.log(f"[{self.label}] Entscheidung: {decision}")
                    with self.lock:
                        # Typed by hand meanwhile, or the tab moved on: the
                        # password must never land on a command line.
                        still = self.responder.should_answer()
                        if decision in ("enter", "type") and still:
                            self.responder.mark_answered()
                        else:
                            self.responder.mark_declined()
                    if decision == "cancel":
                        self.on_status("sudo-Passwort nicht eingegeben")
                        continue
                    if decision == "gone" or not still:
                        continue
                    enter = "\r" if decision == "enter" else ""
                    sent = self.send(self.session_id, password + enter)
                    password = None
                    self.log(f"[{self.label}] Passwort gesendet (Enter: {bool(enter)}) -> {sent}")
                    if not sent:
                        return ("Passwort konnte nicht eingetippt werden – "
                                "per Rechtsklick kopieren")
                    self.on_status("sudo-Passwort eingegeben" if enter
                                   else "sudo-Passwort eingetippt – mit Enter bestätigen")
                elif gave_up:
                    self.log(f"[{self.label}] sudo meldet falsches Passwort: "
                             f"{last_line(self.responder.buffer)[-120:]!r}")
                    if not persistent:
                        return "sudo-Passwort falsch"
                    # A long-lived tab: say so once, then be ready for the
                    # next sudo (the prompt on screen now is left alone).
                    self.on_status("sudo-Passwort falsch")
                    with self.lock:
                        self.responder = SudoResponder()
                if self.closed:
                    return "Tab geschlossen"
        finally:
            try:
                subscription.close()
            except Exception:  # noqa: BLE001
                pass
        return ("fertig" if self.responder.answered
                else "keine sudo-Abfrage gesehen")

    def _password(self) -> Optional[str]:
        if callable(self.password):
            try:
                return self.password()
            except Exception as exc:  # noqa: BLE001
                self.log(f"[{self.label}] Passwort nicht lesbar: {exc!r}")
                return None
        return self.password

    def _decide(self) -> str:
        """Ask the user; ``"gone"`` when the prompt went away meanwhile."""
        if self.ask is None:
            return "enter"
        chosen = threading.Event()
        box = {}

        def on_decision(decision: str) -> None:
            box.setdefault("decision", decision)
            chosen.set()
            self.wake.set()

        close = self.ask(self.label, on_decision, self.session_id)
        while not chosen.wait(0.3):
            with self.lock:
                waiting = self.responder.should_answer()
            if self.stopped.is_set() or self.closed or not waiting:
                close()
                return "gone"
        return box.get("decision", "cancel")

    def stop(self) -> None:
        self.stopped.set()
        self.wake.set()


class CommandTab:
    """One run on one host: open the tab, find its session, watch for sudo."""

    def __init__(self, ctx, nickname: str, command: str, *, title: str,
                 password: Optional[str], log: Callable[[str], None],
                 keep_open: bool = True, source: str = "",
                 ask: Optional[Callable] = None, watch_sudo: bool = True,
                 on_status: Optional[Callable[[str], None]] = None) -> None:
        self.ctx = ctx
        self.nickname = nickname
        # False when the all-tabs sudo helper already watches every tab.
        self.watch_sudo = watch_sudo
        self.command = keep_shell(command) if keep_open else command
        self.title = title
        self.password = password
        self.source = source
        self.ask = ask
        self.log = log
        self.on_status = on_status
        self.stopped = threading.Event()
        self.watch: Optional[SudoWatch] = None

    def start(self) -> None:
        threading.Thread(target=self._run, name=f"terminal-helper-tab-{self.nickname}",
                         daemon=True).start()

    def stop(self) -> None:
        self.stopped.set()
        if self.watch is not None:
            self.watch.stop()

    # --- worker -----------------------------------------------------------
    def _run(self) -> None:
        nick = self.nickname
        try:
            before = {s.session_id for s in self.ctx.list_sessions()}

            opened = threading.Event()
            result = {}

            def _open():
                result["ok"] = self.ctx.open_command_terminal(
                    nick, self.command, title=self.title)
                opened.set()

            self.ctx.run_on_ui_thread(_open)
            opened.wait(10)
            self.log(f"[{nick}] Tab geöffnet -> {result.get('ok')}")
            if not result.get("ok"):
                self._finish("Tab konnte nicht geöffnet werden")
                return
            if not self.watch_sudo:
                self._finish("fertig")
                return
            if not self.password:
                self._finish("geöffnet (kein sudo-Passwort hinterlegt)")
                return
            client = self.ctx.daemon_client()
            if client is None or not hasattr(client, "subscribe_terminal"):
                self._finish("Auto-Fill nicht verfügbar – sudo bitte selbst eingeben")
                return

            session_id = self._find_session(before)
            if session_id is None:
                self._finish("neuer Tab nicht gefunden – sudo bitte selbst eingeben")
                return
            self.log(f"[{nick}] Session gefunden: {session_id} "
                     f"(Passwort-Quelle: {self.source or '?'})")
            self.watch = SudoWatch(
                session_id, self.password,
                subscribe=client.subscribe_terminal,
                send=tab_sender(self.ctx, self.log),
                log=self.log, label=nick, ask=self.ask, on_status=self._status)
            self._finish(self.watch.run())
        except Exception as exc:  # noqa: BLE001 — report, never crash the app
            self.log(f"[{nick}] Fehler: {exc!r}")
            self._finish(t("Fehler: {error}", error=exc))

    def _find_session(self, before: set) -> Optional[str]:
        deadline = time.monotonic() + FIND_SESSION_SECONDS
        while time.monotonic() < deadline and not self.stopped.is_set():
            for s in self.ctx.list_sessions():
                if s.session_id not in before and s.connection.nickname == self.nickname:
                    return s.session_id
            self.stopped.wait(0.2)
        return None

    def _status(self, message: str) -> None:
        if self.on_status is not None:
            self.ctx.run_on_ui_thread(self.on_status, message)

    def _finish(self, message: str) -> None:
        self.log(f"[{self.nickname}] Ende: {message}")
        if message not in ("fertig", "keine sudo-Abfrage gesehen", "Tab geschlossen"):
            self._status(message)


class SnippetRun:
    """Run one snippet on its hosts: a tab per host, all opened at once
    (``gap`` seconds apart, if set), each watched for sudo on its own.

    ``lookup(nickname)`` returns ``(password, source)`` and blocks (keyring);
    it is only called when the snippet offers sudo. ``on_change()`` is called
    on the UI thread when the run starts launching and when it is done.
    """

    def __init__(self, ctx, snippet, *, lookup, ask, log: Callable[[str], None],
                 gap: float = 0.0, on_change: Optional[Callable[[], None]] = None,
                 on_status: Optional[Callable[[str, str], None]] = None,
                 watch_sudo: bool = True) -> None:
        self.ctx = ctx
        self.snippet = snippet
        # False when the all-tabs helper watches every tab anyway.
        self.watch_sudo = watch_sudo
        self.lookup = lookup
        self.ask = ask
        self.log = log
        self.gap = gap
        self.on_change = on_change or (lambda: None)
        self.on_status = on_status or (lambda _host, _msg: None)
        self.tabs: list = []
        self.stopped = threading.Event()
        self.launching = False

    def start(self) -> None:
        self.launching = True
        threading.Thread(target=self._run, name=f"snippet-{self.snippet.name}",
                         daemon=True).start()

    def stop(self) -> None:
        """Open no more tabs and stop typing passwords. Open tabs stay open."""
        self.stopped.set()
        for tab in list(self.tabs):
            tab.stop()

    def _run(self) -> None:
        name = self.snippet.name
        hosts = list(self.snippet.hosts)
        self.log(f"Snippet „{name}“ startet auf {len(hosts)} Host(s)")
        try:
            for i, host in enumerate(hosts):
                if self.stopped.is_set():
                    self.log(f"Snippet „{name}“ gestoppt vor {host}")
                    break
                password, source = None, ""
                if self.snippet.sudo and self.watch_sudo:
                    try:
                        password, source = self.lookup(host)
                    except Exception as exc:  # noqa: BLE001
                        self.log(f"[{host}] Passwort nicht lesbar: {exc!r}")
                tab = CommandTab(
                    self.ctx, host, self.snippet.command,
                    title=f"{host} · {name}", password=password,
                    source=source or "", ask=self.ask, log=self.log,
                    watch_sudo=self.watch_sudo and self.snippet.sudo,
                    on_status=lambda msg, h=host: self.on_status(h, msg))
                self.tabs.append(tab)
                tab.start()
                if self.gap and i < len(hosts) - 1:
                    self.stopped.wait(self.gap)
        finally:
            self.launching = False
            self.ctx.run_on_ui_thread(self.on_change)
