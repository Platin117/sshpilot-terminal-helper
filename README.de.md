# Snippet Terminals für sshPilot

*[English](README.md)*

Ein Plugin für [sshPilot](https://github.com/mfat/sshpilot), das zwei Dinge
nachrüstet, die man von Termius kennt:

1. **Ein Snippet auf mehreren Hosts in echten Terminals ausführen.** Befehl
   und Ziel-Hosts speichern, ▶ drücken – jeder Host bekommt einen eigenen Tab,
   in dem der Befehl läuft. Danach bleibt der Tab eine normale Shell.
2. **Das sudo-Passwort pro Host.** Per Rechtsklick kopieren; fragt ein
   Snippet-Tab danach, tippt das Plugin es nach einer Nachfrage ein.

## Installation (Linux)

Voraussetzung: **sshPilot 6.5** oder neuer.

```bash
git clone https://github.com/Platin117/sshpilot-snippet-terminals.git
cd sshpilot-snippet-terminals
./scripts/install.sh
```

Danach:

1. sshPilot neu starten.
2. **Einstellungen ▸ Plugins ▸ Snippet Terminals** einschalten und die
   Berechtigungen bestätigen.
3. sshPilot noch einmal neu starten (Plugins werden nur beim Start geladen).

**Windows (ungetestet):** den Inhalt von `plugin/` nach
`%LOCALAPPDATA%\sshpilot\plugins\snippet-terminals\` kopieren, dann wie oben.

**Aktualisieren:** `git pull`, `./scripts/install.sh`, sshPilot neu starten.

## Bedienung

### Snippets

1. In der linken Leiste auf das Listen-Symbol klicken (unter „Verbindungen“
   und „Konfiguration“) – oder **Tools ▸ Snippets**.
2. **+** → Name, Befehl (auch mehrzeilig) und Hosts wählen, speichern.
3. **▶** öffnet pro Host einen Tab „Host · Snippet“ und führt den Befehl aus.
   Solange die Tabs aufgehen, stoppt **⏹** den Rest; offene Tabs bleiben.
4. Fragt ein Host nach dem sudo-Passwort, erscheint eine Nachfrage:
   - **Eingeben** – tippt das Passwort und drückt Enter,
   - **Nur eintippen** – tippt es, Enter drückst du selbst,
   - **Abbrechen** – nichts passiert.

   Gibst du das Passwort vorher selbst ein, schließt sich die Nachfrage von
   allein. Nach einem falschen Passwort versucht es das Plugin nicht weiter.

### sudo-Passwort

Rechtsklick auf einen Host:

- **sudo-Passwort kopieren** – in die Zwischenablage; nach 30 Sekunden wird
  sie wieder geleert.
- **sudo-Passwort festlegen…** – speichern oder löschen, wahlweise als
  Standard für alle Hosts ohne eigenes Passwort.

Das Plugin sucht das Passwort in dieser Reihenfolge: eigenes sudo-Passwort
des Hosts → in sshPilot gespeichertes SSH-Passwort → Standard-Passwort.
Gespeichert wird im Schlüsselbund, den sshPilot nutzt; nie in einer Datei
oder im Protokoll.

## Grenzen

- sshPilots eigene Snippets und Seitenleisten-Gruppen sind für Plugins nicht
  lesbar; das Plugin hat eine eigene Snippet-Liste und Host-Auswahl.
- Der Knopf in der linken Leiste und das Eintippen nutzen interne Teile von
  sshPilot. Ändert ein Update die, verschwindet der Knopf (die Liste bleibt
  unter **Tools ▸ Snippets**) und das Passwort wird nicht mehr eingetippt –
  dann per Rechtsklick kopieren.
- sudo wird nur in Tabs beobachtet, die das Plugin öffnet, zwei Minuten lang.

## Lizenz

[GPL-3.0-or-later](LICENSE), wie sshPilot selbst.
