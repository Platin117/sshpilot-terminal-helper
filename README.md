# Snippet Terminals for sshPilot

*[Deutsche Anleitung](README.de.md)*

An [sshPilot](https://github.com/mfat/sshpilot) plugin that adds the two
things I missed coming from Termius:

1. **Run a snippet on several hosts in real terminals.** Save a command and
   the hosts it belongs to, press ▶, and every host gets its own terminal tab
   running the command. Afterwards the tab stays an ordinary shell: scroll
   back, answer prompts, keep working.
2. **The sudo password per host.** Right-click a host to copy its sudo
   password, and when a snippet's tab asks for it, a confirmation pops up and
   types it in for you.

> The user interface is in German for now.

## Features

- **Snippets button in the view rail** (the icon strip at the left edge, next
  to Connections and Configuration). The snippet list opens in the sidebar,
  so the tabs stay visible beside it. Also available under
  **Tools ▸ Snippets**.
- **Snippet list** with search, ▶ to run, ⏹ to stop while tabs are still
  opening (open tabs stay open), ✎ to edit.
- **Editor**: name, multi-line command, target hosts with checkboxes,
  "offer sudo password" switch.
- **One tab per host**, titled `host · snippet`, opened one after another with
  a short gap. The command runs as `<command>; exec $SHELL -l`, so the tab
  turns into a login shell when the command is done.
- **sudo prompt detection** for classic sudo (English and German) and
  sudo-rs (`[sudo: authenticate] Password:`). Before anything is typed, a
  dialog asks: **Eingeben** (type + Enter), **Nur eintippen** (type, you press
  Enter) or **Abbrechen** (cancel). If you answer the prompt yourself first,
  the dialog closes on its own and nothing is typed. After a wrong password
  the plugin stops trying.
- **Right-click a host**: *sudo-Passwort kopieren* (copies it; the clipboard
  is cleared after 30 s if it still holds the password) and
  *sudo-Passwort festlegen…* (set or delete it, optionally as the default for
  all hosts).

### Where the sudo password comes from

In this order:

1. the host's own sudo password set through this plugin,
2. the SSH login password sshPilot has stored for the connection,
3. the default sudo password set through this plugin.

Passwords live in the secret storage sshPilot is configured with (libsecret,
KeePass, Bitwarden, pass …). They are never written to a file or to the
plugin's log, and they are typed into the terminal only after you confirm.

## Installation

Requires **sshPilot 6.5** or newer (plugin API 1). Tested on Linux with the
Flatpak build.

### Linux

```bash
git clone https://github.com/Platin117/sshpilot-snippet-terminals.git
cd sshpilot-snippet-terminals
./scripts/install.sh
```

The script copies the files from `plugin/` into sshPilot's plugin folder:

- Flatpak: `~/.var/app/io.github.mfat.sshpilot/data/sshpilot/plugins/snippet-terminals/`
- other installs: `~/.local/share/sshpilot/plugins/snippet-terminals/`

Then restart sshPilot, open **Preferences ▸ Plugins**, switch on
**Snippet Terminals**, accept the permissions and restart sshPilot once more.

### Windows (untested)

Copy the files from `plugin/` into
`%LOCALAPPDATA%\sshpilot\plugins\snippet-terminals\` and enable the plugin as
above. The plugin is plain Python on top of sshPilot's own GTK, so it should
work, but nobody has tried it yet — reports welcome.

### Updating

Pull and run `./scripts/install.sh` again, then restart sshPilot. Plugins are
only loaded at startup.

## Usage

1. Click the list icon in the left rail (or **Tools ▸ Snippets**).
2. **+** → give it a name, write the command, tick the hosts, save.
3. Press **▶**. One tab per host opens and runs the command.
4. If a host asks for the sudo password, confirm the dialog.

## Limitations

- sshPilot's built-in snippets can't be read by plugins, so this plugin keeps
  its own list (`snippets.json` in the plugin's data folder).
- Sidebar groups can't be read by plugins either; hosts are picked one by one.
- The rail button and typing into a tab use sshPilot internals that are not
  part of the plugin API. If an sshPilot update moves them, the rail button
  disappears (the list stays under **Tools ▸ Snippets**) and the password
  is not typed any more — copy it by right-click instead. Details in
  [docs/how-it-works.md](docs/how-it-works.md).
- sudo is only watched in tabs this plugin opens, for two minutes after
  opening.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/pytest
```

The tests cover the prompt detection, the snippet store and the run logic
without sshPilot or GTK. A debug log (never containing passwords) is written
to `plugin-data/snippet-terminals/debug.log` in sshPilot's data folder.

## License

[GPL-3.0-or-later](LICENSE), like sshPilot itself.
