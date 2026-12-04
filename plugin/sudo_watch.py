"""Recognising a sudo password prompt in terminal text.

Pure logic, no GTK and no sshPilot imports, so pytest covers it.
"""

from __future__ import annotations

import re

# CSI / OSC / other escape sequences a terminal replay is full of.
_ANSI = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"        # CSI ... final byte
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC ... BEL / ST
    r"|\x1b[@-Z\\-_]"                 # two-byte escapes
)

# "[sudo] password for chris:", "[sudo] Passwort für chris:" (sudo) and
# "[sudo: authenticate] Password:" (sudo-rs, Ubuntu 25.10+).
_PROMPT = re.compile(r"\[sudo(?:\]|:[^\]\n]*\])[^\n]*:[ \t]*$")

# sudo's answer to a wrong password, English and German.
_RETRY = re.compile(
    r"Sorry, try again|Entschuldigung, versuchen Sie es noch einmal"
    r"|incorrect password attempt|falsche Passworteingabe"
    r"|Authentication failed",
    re.IGNORECASE,
)


def clean(text: str) -> str:
    """Strip escape sequences and carriage returns from terminal output."""
    text = _ANSI.sub("", text or "")
    # "\r\n" is a newline; a lone "\r" rewrites the line, keep what follows it.
    text = text.replace("\r\n", "\n")
    return "\n".join(line.rsplit("\r", 1)[-1] for line in text.split("\n"))


def last_line(text: str) -> str:
    """The last line that is not blank."""
    for line in reversed(clean(text).split("\n")):
        if line.strip():
            return line
    return ""


def waiting_for_password(text: str) -> bool:
    """True when the terminal currently ends in a sudo password prompt."""
    return bool(_PROMPT.search(last_line(text)))


def wrong_password(text: str) -> bool:
    return bool(_RETRY.search(clean(text)))


class SudoResponder:
    """Watches a terminal's output as it streams in and decides when to type
    the password: when the output ends in a sudo prompt. After an answer the
    buffer starts over, so the same prompt is never answered twice; once sudo
    says the password was wrong it stops for good."""

    KEEP = 8 * 1024

    def __init__(self) -> None:
        self.buffer = ""
        self.answered = 0
        self.gave_up = False

    def feed(self, text: str) -> None:
        self.buffer = (self.buffer + (text or ""))[-self.KEEP:]

    def should_answer(self) -> bool:
        if self.gave_up:
            return False
        # Cheap check first: busy tabs stream a lot, and a prompt always
        # ends in ":" (plus a space) within the last few characters.
        if ":" not in self.buffer[-64:]:
            return False
        if self.answered and wrong_password(self.buffer):
            self.gave_up = True
            return False
        return waiting_for_password(self.buffer[-2048:])

    def mark_answered(self) -> None:
        self.answered += 1
        self.buffer = ""

    def mark_declined(self) -> None:
        """The user said no (or typed it): forget this prompt, no answer."""
        self.buffer = ""
