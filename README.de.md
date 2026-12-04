# Terminal Helper für sshPilot

*[English](README.md)*

Ein Plugin für [sshPilot](https://github.com/mfat/sshpilot), das zwei Dinge
nachrüstet, die man von Termius kennt:

1. **Das sudo-Passwort pro Host.** Per Rechtsklick kopieren. Fragt ein
   SSH-Tab danach, tippt das Plugin es nach einer Nachfrage ein.
2. **Snippets auf mehreren Hosts, in echten Terminals.** Befehl und Ziel-Hosts
   speichern, ▶ drücken: Jeder Host bekommt einen eigenen Tab, in dem der
   Befehl läuft. Danach bleibt der Tab eine normale Shell.

Beide Teile lassen sich in den Einstellungen des Plugins abschalten (Zahnrad
unter **Einstellungen ▸ Plugins**).

## Installation

Voraussetzung: **sshPilot 6.5** oder neuer.

**In sshPilot** (sobald das Plugin in der Plugin-Liste steht):

1. **Einstellungen ▸ Plugins ▸ Verfügbare Plugins** öffnen.
2. **Terminal Helper** einschalten und die Berechtigungen bestätigen.
3. sshPilot neu starten.

**Linux, aus dem Quellcode:**

```bash
git clone https://github.com/Platin117/sshpilot-terminal-helper.git
cd sshpilot-terminal-helper
./scripts/install.sh
```

Danach:

1. sshPilot neu starten.
2. **Einstellungen ▸ Plugins ▸ Terminal Helper** einschalten und die
   Berechtigungen bestätigen.
3. sshPilot noch einmal neu starten (Plugins werden nur beim Start geladen).

**Windows (ungetestet):** `terminal-helper.zip` aus dem
[neuesten Release](https://github.com/Platin117/sshpilot-terminal-helper/releases/latest)
laden und über **Einstellungen ▸ Plugins ▸ Plugin installieren…** einspielen.

**Umstieg von „Snippet Terminals“** (so hieß das Plugin vor 0.4.0):

1. Das alte Plugin ausschalten.
2. Terminal Helper einschalten und sshPilot neu starten.

Beim ersten Start übernimmt Terminal Helper die Snippets und die
gespeicherten sudo-Passwörter. Danach kann das alte Plugin weg.

**Aktualisieren:** `git pull`, `./scripts/install.sh`, sshPilot neu starten.

## Bedienung

### sudo-Passwort

Fragt ein SSH-Tab nach dem sudo-Passwort, erscheint oben in diesem Tab eine
Leiste (der Tab wird markiert, so siehst du bei mehreren Hosts, welche warten):

- **Eingeben**: tippt das Passwort und drückt Enter,
- **Nur eintippen**: tippt es, Enter drückst du selbst,
- **Abbrechen**: nichts passiert.

Gibst du das Passwort vorher selbst ein, schließt sich die Nachfrage von
allein. War das Passwort falsch, lässt das Plugin diese Abfrage in Ruhe; beim
nächsten sudo fragt es wieder.

Rechtsklick auf einen Host:

- **sudo-Passwort kopieren**: in die Zwischenablage; nach 30 Sekunden wird
  sie wieder geleert.
- **sudo-Passwort festlegen…** (nur mit **Eigene sudo-Passwörter** in den
  Einstellungen): speichern oder löschen, wahlweise als Standard für alle
  Hosts ohne eigenes Passwort.

Normalerweise ist es das SSH-Passwort, das sshPilot für den Host gespeichert
hat. Mit **Eigene sudo-Passwörter** sucht das Plugin in dieser Reihenfolge:

1. eigenes sudo-Passwort des Hosts,
2. in sshPilot gespeichertes SSH-Passwort,
3. Standard-Passwort.

Gespeichert wird im Schlüsselbund, den sshPilot nutzt, nie in einer Datei
oder im Protokoll.

### Snippets

1. In der linken Leiste auf `{ }` klicken, oder **Tools ▸ Snippets**.
2. **+** → Name, Befehl (auch mehrzeilig) und Hosts wählen, speichern.
3. **▶** öffnet pro Host einen Tab „Host · Snippet“ und führt den Befehl aus.
   Alle Tabs gehen gleichzeitig auf.

## Grenzen

- sshPilots eigene Snippets und Seitenleisten-Gruppen sind für Plugins nicht
  lesbar. Das Plugin hat deshalb eine eigene Snippet-Liste und Host-Auswahl.
- Der Knopf in der linken Leiste und das Eintippen nutzen interne Teile von
  sshPilot. Ändert ein Update die:
  - verschwindet der Knopf (die Liste bleibt unter **Tools ▸ Snippets**),
  - wird das Passwort nicht mehr eingetippt; dann per Rechtsklick kopieren.
- Beobachtet werden nur SSH-Tabs, keine lokalen Terminals.

## Lizenz

[GPL-3.0-or-later](LICENSE), wie sshPilot selbst.
