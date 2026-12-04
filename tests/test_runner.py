import threading
import time
from types import SimpleNamespace as NS

from conftest import runner


class FakeClient:
    """The daemon client's terminal subscription."""

    def __init__(self, ctx):
        self.ctx = ctx

    def subscribe_terminal(self, session_id, on_output):
        assert session_id == "new"
        self.ctx.on_output = on_output
        return NS(close=lambda: None)


class FakeCtx:
    """Pretends to be sshPilot: one host whose new tab asks for sudo."""

    def __init__(self, prompt_after=0.2):
        self.sessions = [NS(session_id="old", connection=NS(nickname="dev"))]
        self.sent = []
        self.opened = []
        self.on_output = None
        self.prompt_after = prompt_after

    def daemon_client(self):
        return FakeClient(self)

    @property
    def _host(self):
        """The plugin host's session registry with the new tab's widget."""
        widget = NS(has_input_ownership=True,
                    feed_child_data=lambda data: self.send_terminal("new", data.decode()))
        return NS(_terminal_widgets={"new": lambda: widget})

    def list_sessions(self):
        return list(self.sessions)

    def run_on_ui_thread(self, fn, *args):
        fn(*args)

    def open_command_terminal(self, nickname, command, title=None):
        self.opened.append((nickname, command, title))
        self.sessions.append(NS(session_id="new", connection=NS(nickname=nickname)))
        threading.Timer(self.prompt_after, self._prompt).start()
        return True

    def _emit(self, data):
        while self.on_output is None:
            time.sleep(0.01)
        self.on_output(NS(data=data, eof=False))

    def _prompt(self):
        self._emit(b"$ sudo whoami\r\n[sudo: authenticate] ")
        self._emit(b"Password: ")

    def send_terminal(self, session_id, text):
        self.sent.append(text)
        self._emit(b"\r\nroot\r\n$ ")
        return True


def test_keep_shell_wraps_command():
    assert runner.keep_shell("apt update;") == 'apt update; exec "${SHELL:-/bin/sh}" -l'


def test_types_password_once(monkeypatch):
    monkeypatch.setattr(runner, "WATCH_SECONDS", 1.0)
    ctx, statuses, logs = FakeCtx(), [], []
    tab = runner.CommandTab(ctx, "dev", "sudo whoami", title="dev · t",
                            password="geheim", log=logs.append,
                            on_status=statuses.append)
    tab.start()
    deadline = time.monotonic() + 3
    while "sudo-Passwort eingegeben" not in statuses and time.monotonic() < deadline:
        time.sleep(0.02)
    assert ctx.sent == ["geheim\r"]
    assert ctx.opened[0][1].endswith('exec "${SHELL:-/bin/sh}" -l')
    assert not any("geheim" in line for line in logs)   # never logged
    tab.stop()


def test_tab_sender_types_through_the_tab_widget():
    fed, logs = [], []
    widget = NS(has_input_ownership=True, feed_child_data=fed.append)
    ctx = NS(_host=NS(_terminal_widgets={"s1": lambda: widget}),
             run_on_ui_thread=lambda fn, *a: fn(*a),
             send_terminal=lambda *_a: (_ for _ in ()).throw(AssertionError("not used")))
    assert runner.tab_sender(ctx, logs.append)("s1", "pw\r")
    assert fed == [b"pw\r"]


def test_tab_sender_never_steals_the_keyboard():
    sent = []
    ctx = NS(_host=NS(_terminal_widgets={}), run_on_ui_thread=lambda fn, *a: fn(*a),
             send_terminal=lambda sid, text: sent.append((sid, text)) or True)
    assert runner.tab_sender(ctx, lambda _m: None)("s9", "x") is False
    assert sent == []


def test_snippet_run_opens_a_tab_per_host_and_stops(monkeypatch):
    opened, lookups = [], []

    class Ctx:
        def list_sessions(self):
            return []

        def run_on_ui_thread(self, fn, *a):
            fn(*a)

        def open_command_terminal(self, nickname, command, title=None):
            opened.append((nickname, title))
            return True

    snippet = NS(name="Updates", command="sudo apt update", hosts=["a", "b", "c"],
                 sudo=True)
    changes = []

    def lookup(host):
        lookups.append(host)
        return (None, None)                     # no password: just open tabs

    run = runner.SnippetRun(Ctx(), snippet, lookup=lookup, ask=None,
                            log=lambda _m: None, gap=0.01,
                            on_change=lambda: changes.append(1))
    run.start()
    deadline = time.monotonic() + 2
    while run.launching and time.monotonic() < deadline:
        time.sleep(0.01)
    time.sleep(0.1)
    assert [o[0] for o in opened] == ["a", "b", "c"]
    assert opened[0][1] == "a · Updates"
    assert lookups == ["a", "b", "c"]
    assert changes == [1]

    opened.clear()
    stopper = runner.SnippetRun(Ctx(), snippet, lookup=lookup, ask=None,
                                log=lambda _m: None, gap=0.3)
    stopper.start()
    time.sleep(0.1)
    stopper.stop()
    time.sleep(0.4)
    assert len(opened) == 1                     # stopped before the second host


def _watch_with(decision, *, after_prompt=b""):
    """Run a SudoWatch whose confirmation answers ``decision``."""
    feed = {}
    sent, statuses = [], []

    def subscribe(_sid, on_output):
        feed["out"] = on_output
        return NS(close=lambda: None)

    def ask(_label, on_decision, _session_id=None):
        if after_prompt:                          # user typed it meanwhile
            feed["out"](NS(data=after_prompt, eof=False))
        if decision != "never":
            threading.Timer(0.05, on_decision, [decision]).start()
        return lambda: statuses.append("closed")

    watch = runner.SudoWatch("s", "pw", subscribe=subscribe,
                             send=lambda _s, t: sent.append(t) or True,
                             log=lambda _m: None, label="dev", seconds=0.8,
                             ask=ask, on_status=statuses.append)
    t = threading.Thread(target=watch.run)
    t.start()
    while "out" not in feed:
        time.sleep(0.01)
    feed["out"](NS(data=b"[sudo: authenticate] Password: ", eof=False))
    t.join(3)
    return sent, statuses


def test_confirm_enter():
    assert _watch_with("enter")[0] == ["pw\r"]


def test_confirm_type_without_enter():
    assert _watch_with("type")[0] == ["pw"]


def test_confirm_cancel_sends_nothing():
    sent, statuses = _watch_with("cancel")
    assert sent == [] and "sudo-Passwort nicht eingegeben" in statuses


def test_prompt_gone_closes_dialog_and_sends_nothing():
    sent, statuses = _watch_with("never", after_prompt=b"\r\nroot\r\n$ ")
    assert sent == [] and "closed" in statuses
