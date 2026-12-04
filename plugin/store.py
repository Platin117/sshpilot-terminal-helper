"""The snippets: name, command, target hosts. Kept as JSON in the plugin's
own data directory. Pure Python, no GTK — pytest covers it."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from typing import Callable, List, Optional

FORMAT = 1


@dataclass
class Snippet:
    name: str
    command: str
    hosts: List[str] = field(default_factory=list)
    sudo: bool = True              # offer the sudo password (with confirmation)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @classmethod
    def from_dict(cls, data: dict) -> Optional["Snippet"]:
        try:
            name = str(data.get("name", "")).strip()
            command = str(data.get("command", ""))
            if not name or not command.strip():
                return None
            hosts = [str(h) for h in data.get("hosts", []) if str(h).strip()]
            return cls(name=name, command=command,
                       hosts=list(dict.fromkeys(hosts)),
                       sudo=bool(data.get("sudo", True)),
                       id=str(data.get("id") or uuid.uuid4().hex))
        except (AttributeError, TypeError):
            return None

    def summary(self, limit: int = 3) -> str:
        """'3 Hosts: a, b, c' — for the list."""
        if not self.hosts:
            from .i18n import t
            return t("Keine Hosts gewählt")
        shown = ", ".join(self.hosts[:limit])
        more = f" +{len(self.hosts) - limit}" if len(self.hosts) > limit else ""
        word = "Host" if len(self.hosts) == 1 else "Hosts"
        return f"{len(self.hosts)} {word}: {shown}{more}"


class SnippetStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self._snippets: List[Snippet] = []
        self._listeners: List[Callable[[], None]] = []
        self.load()

    # --- listeners ----------------------------------------------------------
    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(callback)
        return lambda: self._listeners.remove(callback) if callback in self._listeners else None

    def _changed(self) -> None:
        self.save()
        for callback in list(self._listeners):
            try:
                callback()
            except Exception:  # noqa: BLE001 — one broken view must not stop the rest
                pass

    # --- persistence --------------------------------------------------------
    def load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            self._snippets = []
            return
        except (OSError, ValueError):
            # Keep a broken file for inspection instead of overwriting it.
            try:
                os.replace(self.path, self.path + ".broken")
            except OSError:
                pass
            self._snippets = []
            return
        items = data.get("snippets", []) if isinstance(data, dict) else []
        self._snippets = [s for s in map(Snippet.from_dict, items) if s is not None]

    def save(self) -> None:
        folder = os.path.dirname(self.path) or "."
        os.makedirs(folder, exist_ok=True)
        payload = {"format": FORMAT, "snippets": [asdict(s) for s in self._snippets]}
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".snippets-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # --- queries ------------------------------------------------------------
    def all(self) -> List[Snippet]:
        return sorted(self._snippets, key=lambda s: s.name.casefold())

    def get(self, snippet_id: str) -> Optional[Snippet]:
        return next((s for s in self._snippets if s.id == snippet_id), None)

    def search(self, text: str) -> List[Snippet]:
        needle = (text or "").strip().casefold()
        if not needle:
            return self.all()
        return [s for s in self.all()
                if needle in s.name.casefold() or needle in s.command.casefold()
                or any(needle in h.casefold() for h in s.hosts)]

    # --- changes ------------------------------------------------------------
    def put(self, snippet: Snippet) -> None:
        """Add, or replace the snippet with the same id."""
        for i, existing in enumerate(self._snippets):
            if existing.id == snippet.id:
                self._snippets[i] = snippet
                break
        else:
            self._snippets.append(snippet)
        self._changed()

    def delete(self, snippet_id: str) -> bool:
        before = len(self._snippets)
        self._snippets = [s for s in self._snippets if s.id != snippet_id]
        if len(self._snippets) != before:
            self._changed()
            return True
        return False

    def forget_host(self, nickname: str) -> None:
        """A connection was deleted: take it out of every snippet."""
        touched = False
        for s in self._snippets:
            if nickname in s.hosts:
                s.hosts = [h for h in s.hosts if h != nickname]
                touched = True
        if touched:
            self._changed()
