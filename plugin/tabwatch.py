"""The sudo helper for every SSH tab, not only the snippet tabs.

One ``SudoWatch`` per open session, for as long as the tab lives. It follows
the tab's output as it arrives (no polling) and only does real work when the
output ends in ":" — so idle and busy tabs cost next to nothing. The password
is looked up only when a prompt shows up, and typed only after confirmation.
"""

from __future__ import annotations

import threading
from typing import Callable, Dict

from .runner import SudoWatch, tab_sender


class AllTabsSudo:
    def __init__(self, ctx, *, lookup, ask, log: Callable[[str], None],
                 on_status: Callable[[str, str], None]) -> None:
        """``lookup(nickname)`` returns ``(password, source)`` and may block."""
        self.ctx = ctx
        self.lookup = lookup
        self.ask = ask
        self.log = log
        self.on_status = on_status
        self.enabled = False
        self.watches: Dict[str, SudoWatch] = {}
        self.lock = threading.Lock()

    # --- switching -------------------------------------------------------------
    def set_enabled(self, enabled: bool) -> None:
        if enabled == self.enabled:
            return
        self.enabled = enabled
        if enabled:
            threading.Thread(target=self._watch_open_tabs, daemon=True,
                             name="terminal-helper-tabs").start()
        else:
            self.stop_all()
        self.log(f"sudo-Hilfe in allen Tabs: {'an' if enabled else 'aus'}")

    def _watch_open_tabs(self) -> None:
        try:
            for session in self.ctx.list_sessions():
                self.watch(session.session_id, session.connection.nickname)
        except Exception as exc:  # noqa: BLE001
            self.log(f"Offene Tabs nicht lesbar: {exc!r}")

    # --- events ----------------------------------------------------------------
    def on_session_opened(self, info) -> None:
        if self.enabled and info is not None:
            self.watch(info.session_id, info.connection.nickname)

    def on_session_closed(self, info) -> None:
        if info is not None:
            self.unwatch(info.session_id)

    # --- watches ---------------------------------------------------------------
    def watch(self, session_id: str, nickname: str) -> bool:
        if not self.enabled or not session_id or not nickname:
            return False
        client = self.ctx.daemon_client()
        if client is None or not hasattr(client, "subscribe_terminal"):
            return False
        with self.lock:
            if session_id in self.watches:
                return False
            watch = SudoWatch(
                session_id, lambda n=nickname: self.lookup(n)[0],
                subscribe=client.subscribe_terminal,
                send=tab_sender(self.ctx, self.log),
                log=self.log, label=nickname, seconds=None, ask=self.ask,
                on_status=lambda msg, n=nickname: self.on_status(n, msg))
            self.watches[session_id] = watch
        threading.Thread(target=self._run, args=(session_id, watch), daemon=True,
                         name=f"terminal-helper-{nickname}").start()
        return True

    def _run(self, session_id: str, watch: SudoWatch) -> None:
        try:
            watch.run()
        except Exception as exc:  # noqa: BLE001
            self.log(f"[{watch.label}] Beobachtung beendet: {exc!r}")
        finally:
            with self.lock:
                if self.watches.get(session_id) is watch:
                    del self.watches[session_id]

    def unwatch(self, session_id: str) -> None:
        with self.lock:
            watch = self.watches.pop(session_id, None)
        if watch is not None:
            watch.stop()

    def stop_all(self) -> None:
        with self.lock:
            watches, self.watches = list(self.watches.values()), {}
        for watch in watches:
            watch.stop()
