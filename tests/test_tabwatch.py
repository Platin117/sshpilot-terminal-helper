import threading
import time
from types import SimpleNamespace as NS

from conftest import tabwatch


class Tab:
    """One open SSH tab: its output stream and the widget input."""

    def __init__(self):
        self.out = None
        self.typed = []

    def emit(self, data):
        deadline = time.monotonic() + 2
        while self.out is None and time.monotonic() < deadline:
            time.sleep(0.01)
        self.out(NS(data=data, eof=False))


class Ctx:
    def __init__(self, tabs):
        self.tabs = tabs                                  # session id -> Tab
        self._host = NS(_terminal_widgets={
            sid: (lambda tab=tab: NS(has_input_ownership=True,
                                     feed_child_data=lambda d: tab.typed.append(d)))
            for sid, tab in tabs.items()})

    def list_sessions(self):
        return [NS(session_id=sid, connection=NS(nickname=f"host-{sid}"))
                for sid in self.tabs]

    def daemon_client(self):
        def subscribe(sid, on_output):
            self.tabs[sid].out = on_output
            return NS(close=lambda: None)
        return NS(subscribe_terminal=subscribe)

    def run_on_ui_thread(self, fn, *args):
        fn(*args)


def _wait(cond, seconds=2):
    deadline = time.monotonic() + seconds
    while not cond() and time.monotonic() < deadline:
        time.sleep(0.02)
    return cond()


def make(tabs, decision="enter", passwords=None):
    lookups = []

    def lookup(nick):
        lookups.append(nick)
        return ((passwords or {}).get(nick, "pw"), "test")

    def ask(_label, on_decision, _session_id=None):
        threading.Timer(0.02, on_decision, [decision]).start()
        return lambda: None

    helper = tabwatch.AllTabsSudo(Ctx(tabs), lookup=lookup, ask=ask,
                                  log=lambda _m: None, on_status=lambda *_a: None)
    return helper, lookups


def test_watches_open_tabs_and_types_after_confirmation():
    tab = Tab()
    helper, lookups = make({"s1": tab})
    helper.set_enabled(True)
    assert _wait(lambda: "s1" in helper.watches)
    assert lookups == []                      # no password held while idle
    tab.emit(b"$ sudo apt update\r\n[sudo] password for u: ")
    assert _wait(lambda: tab.typed == [b"pw\r"])
    assert lookups == ["host-s1"]
    helper.stop_all()


def test_new_and_closed_tabs_follow_the_events():
    tab = Tab()
    helper, _ = make({})
    helper.set_enabled(True)
    helper.ctx.tabs["s2"] = tab
    helper.ctx._host._terminal_widgets["s2"] = lambda: NS(
        has_input_ownership=True, feed_child_data=tab.typed.append)
    helper.on_session_opened(NS(session_id="s2", connection=NS(nickname="web")))
    assert "s2" in helper.watches
    helper.on_session_closed(NS(session_id="s2"))
    assert "s2" not in helper.watches


def test_carries_on_after_a_wrong_password():
    tab = Tab()
    helper, lookups = make({"s1": tab})
    helper.set_enabled(True)
    tab.emit(b"[sudo: authenticate] Password: ")
    assert _wait(lambda: len(tab.typed) == 1)
    tab.emit(b"\r\nsudo: Authentication failed, try again.\r\n[sudo: authenticate] Password: ")
    time.sleep(0.3)
    assert len(tab.typed) == 1                # the retry prompt is left alone
    tab.emit(b"\r\nsudo: 3 incorrect password attempts\r\n$ sudo id\r\n"
             b"[sudo: authenticate] Password: ")
    assert _wait(lambda: len(tab.typed) == 2)  # a later sudo is offered again
    helper.stop_all()


def test_switching_off_stops_every_watch():
    helper, _ = make({"s1": Tab(), "s2": Tab()})
    helper.set_enabled(True)
    assert _wait(lambda: len(helper.watches) == 2)
    helper.set_enabled(False)
    assert helper.watches == {}
    helper.on_session_opened(NS(session_id="s3", connection=NS(nickname="x")))
    assert helper.watches == {}


def test_no_password_no_question():
    tab = Tab()
    asked = []
    helper = tabwatch.AllTabsSudo(
        Ctx({"s1": tab}), lookup=lambda _n: (None, None),
        ask=lambda *a: asked.append(a) or (lambda: None),
        log=lambda _m: None, on_status=lambda *_a: None)
    helper.set_enabled(True)
    tab.emit(b"[sudo] password for u: ")
    time.sleep(0.3)
    assert asked == [] and tab.typed == []
    helper.stop_all()
