"""German or English UI text, by the system language.

The plugin is written with German strings; ``t()`` returns the English text
unless the language is German. Placeholders are filled after translation:
``t("sudo-Passwort für {host} gelöscht", host=nick)``.
"""

from __future__ import annotations

import os

EN = {
    # right-click menu, Tools page, rail
    "sudo-Passwort kopieren": "Copy sudo password",
    "sudo-Passwort festlegen…": "Set sudo password…",
    # snippet list
    "Neues Snippet": "New snippet",
    "Snippets durchsuchen": "Search snippets",
    "Noch keine Snippets": "No snippets yet",
    "Ein Snippet ist ein Befehl, der auf mehreren Hosts gleichzeitig läuft – "
    "jeder in seinem eigenen Tab.":
        "A snippet is a command that runs on several hosts at once – each in its own tab.",
    "Snippet anlegen": "Create snippet",
    "Nichts gefunden": "Nothing found",
    "Stoppen": "Stop",
    "Auf {count} Host(s) ausführen": "Run on {count} host(s)",
    "Bearbeiten": "Edit",
    "Keine Hosts gewählt": "No hosts chosen",
    # editor
    "Snippet bearbeiten": "Edit snippet",
    "Abbrechen": "Cancel",
    "Speichern": "Save",
    "Befehl": "Command",
    "Läuft auf jedem Host in einem eigenen Tab. Danach bleibt der Tab eine normale Shell.":
        "Runs on every host in its own tab. Afterwards the tab stays an ordinary shell.",
    "sudo-Passwort anbieten": "Offer the sudo password",
    "Fragt ein Host nach dem sudo-Passwort, erscheint die Nachfrage":
        "When a host asks for the sudo password, you are asked before it is typed",
    "Alle": "All",
    "Keine": "None",
    "Keine SSH-Verbindungen gefunden.": "No SSH connections found.",
    "Verbindung gibt es nicht mehr": "Connection no longer exists",
    "Snippet löschen": "Delete snippet",
    "Snippet löschen?": "Delete snippet?",
    "„{name}“ wird gelöscht.": "“{name}” will be deleted.",
    "Löschen": "Delete",
    # runs
    "„{name}“ läuft auf {count} Host(s)": "“{name}” is running on {count} host(s)",
    "„{name}“ gestoppt – offene Tabs bleiben": "“{name}” stopped – open tabs stay open",
    "sudo-Passwort nicht eingegeben": "sudo password not entered",
    "sudo-Passwort eingegeben": "sudo password entered",
    "sudo-Passwort eingetippt – mit Enter bestätigen":
        "sudo password typed – press Enter to confirm",
    "sudo-Passwort falsch": "wrong sudo password",
    "Tab geschlossen": "tab closed",
    "Passwort konnte nicht eingetippt werden – per Rechtsklick kopieren":
        "could not type the password – copy it by right-click",
    "Tab konnte nicht geöffnet werden": "could not open the tab",
    "geöffnet (kein sudo-Passwort hinterlegt)": "opened (no sudo password stored)",
    "Auto-Fill nicht verfügbar – sudo bitte selbst eingeben":
        "auto-fill unavailable – please enter the sudo password yourself",
    "neuer Tab nicht gefunden – sudo bitte selbst eingeben":
        "new tab not found – please enter the sudo password yourself",
    "Fehler: {error}": "error: {error}",
    # passwords
    "Schlüsselbund nicht erreichbar: {error}": "Secret storage not reachable: {error}",
    "{host}: {source} kopiert (wird nach {seconds} s gelöscht)":
        "{host}: {source} copied (cleared after {seconds} s)",
    "eigenes sudo-Passwort": "own sudo password",
    "SSH-Passwort aus SSH Pilot": "SSH password from sshPilot",
    "Standard-Passwort": "default password",
    "sudo-Passwort": "sudo password",
    "Für {host} ist ein eigenes Passwort gespeichert.":
        "{host} has its own password stored.",
    "{host} nutzt bisher das Standard-Passwort.": "{host} uses the default password so far.",
    "Für {host} ist noch kein Passwort gespeichert.": "No password stored for {host} yet.",
    "Neues Passwort": "New password",
    "Als Standard für alle Hosts ohne eigenes Passwort":
        "Use as default for all hosts without their own password",
    "Standard-Passwort gespeichert": "Default password saved",
    "sudo-Passwort für {host} gespeichert": "sudo password for {host} saved",
    "Speichern fehlgeschlagen: {error}": "Saving failed: {error}",
    "sudo-Passwort für {host} gelöscht": "sudo password for {host} deleted",
    "Löschen fehlgeschlagen: {error}": "Deleting failed: {error}",
    # settings page
    "Terminal Helper – Einstellungen": "Terminal Helper settings",
    "Funktionen": "Features",
    "sudo-Hilfe in allen Tabs": "sudo helper in every tab",
    "Erkennt die sudo-Abfrage in jedem SSH-Tab und bietet das Passwort nach "
    "Nachfrage an. Wirkt sofort.":
        "Notices the sudo prompt in every SSH tab and offers the password after "
        "asking you. Takes effect at once.",
    "Knopf { } in der linken Leiste und Tools ▸ Snippets. Wirkt nach einem Neustart.":
        "The { } button in the left rail and Tools ▸ Snippets. Takes effect after a restart.",
    "Genommen wird das SSH-Passwort, das SSH Pilot für den Host gespeichert hat. "
    "Eingetippt wird erst nach deiner Bestätigung; per Rechtsklick auf einen Host "
    "lässt es sich kopieren.":
        "The SSH password sshPilot stores for the host is used. Nothing is typed "
        "before you confirm; right-click a host to copy it.",
    "Eigene sudo-Passwörter": "Own sudo passwords",
    "Für Hosts, deren sudo-Passwort ein anderes ist: Rechtsklick ▸ „sudo-Passwort "
    "festlegen…“, auch als Standard für alle Hosts. Hat dann Vorrang vor dem "
    "SSH-Passwort. Ausblenden des Menüeintrags wirkt nach einem Neustart.":
        "For hosts whose sudo password differs: right-click ▸ “Set sudo "
        "password…”, also as a default for all hosts. It then comes before the "
        "SSH password. Hiding the menu entry takes effect after a restart.",
    # confirmation
    "sudo-Passwort eingeben?": "Enter the sudo password?",
    "Der Tab „{label}“ fragt nach dem sudo-Passwort.":
        "The tab “{label}” asks for the sudo password.",
    "Nur eintippen": "Type only",
    "sudo-Passwort für „{label}“ eingeben?": "Enter the sudo password for “{label}”?",
    "Eingeben": "Enter",
}


def is_german() -> bool:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return value.split(":")[0].lower().startswith("de")
    return False


_GERMAN = is_german()


def t(text: str, **values) -> str:
    out = text if _GERMAN else EN.get(text, text)
    return out.format(**values) if values else out
