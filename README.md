# Terminal Helper for sshPilot

*[Deutsche Anleitung](README.de.md)*

An [sshPilot](https://github.com/mfat/sshpilot) plugin that adds the two
things I missed coming from Termius:

1. **The sudo password per host.** Right-click a host to copy it. When any
   SSH tab asks for it, a confirmation pops up and types it in for you.
2. **Snippets on several hosts, in real terminals.** Save a command and the
   hosts it belongs to, press ▶, and every host gets its own terminal tab
   running the command. Afterwards the tab stays an ordinary shell.

The interface follows the system language (German or English). Both parts can
be switched off in the plugin's settings (the gear in **Preferences ▸ Plugins**).

## Features

- **sudo helper in every SSH tab.** It detects classic sudo prompts (English
  and German) and sudo-rs prompts (`[sudo: authenticate] Password:`). Before
  anything is typed, a bar at the top of that tab asks (the tab gets an
  attention mark, so with several hosts you see which tabs are waiting):
  - **Enter**: type the password and press Enter,
  - **Type only**: type it, you press Enter,
  - **Cancel**: nothing happens.

  If you answer the prompt yourself first, the dialog closes on its own and
  nothing is typed. After a wrong password the plugin leaves that prompt
  alone, and the next sudo gets offered again. The password is looked up only
  when a prompt appears.
- **Right-click a host**:
  - *Copy sudo password*: the clipboard is cleared after 30 s if it still
    holds the password.
  - *Set sudo password…* (only with **Own sudo passwords** switched on in
    the settings): set or delete it, optionally as the default for all hosts.
- **Snippets button `{ }` in the view rail** (the icon strip at the left
  edge). The snippet list opens in the sidebar, so the tabs stay visible
  beside it. It is also under **Tools ▸ Snippets**. The list has search,
  ▶ run, ⏹ stop (tabs already open stay open) and ✎ edit.
- **One tab per host**, titled `host · snippet`, all opened at once.
  The command runs as `<command>; exec $SHELL -l`, so the tab turns into a
  login shell when the command is done.

### Where the sudo password comes from

Normally it is the SSH password sshPilot stores for the connection. With
**Own sudo passwords** switched on, the plugin checks these in order:

1. the host's own sudo password set through this plugin,
2. the SSH login password sshPilot has stored for the connection,
3. the default sudo password set through this plugin.

Passwords live in the secret storage sshPilot is configured with (libsecret,
KeePass, Bitwarden, pass …). They are never written to a file or to the
plugin's log, and they are typed into the terminal only after you confirm.

## Installation

Requires **sshPilot 6.5** or newer (plugin API 1). Tested on Linux with the
Flatpak build.

### From sshPilot (once listed in the plugin index)

1. Open **Preferences ▸ Plugins ▸ Available Plugins**.
2. Switch on **Terminal Helper** and accept the permissions.
3. Restart sshPilot.

### Linux, from source

```bash
git clone https://github.com/Platin117/sshpilot-terminal-helper.git
cd sshpilot-terminal-helper
./scripts/install.sh
```

The script copies the files from `plugin/` into sshPilot's plugin folder:

- Flatpak: `~/.var/app/io.github.mfat.sshpilot/data/sshpilot/plugins/terminal-helper/`
- other installs: `~/.local/share/sshpilot/plugins/terminal-helper/`

Then:

1. Restart sshPilot.
2. Open **Preferences ▸ Plugins** and switch on **Terminal Helper**.
3. Accept the permissions and restart sshPilot once more.

### Windows (untested)

Download `terminal-helper.zip` from the
[latest release](https://github.com/Platin117/sshpilot-terminal-helper/releases/latest).
Install it with **Preferences ▸ Plugins ▸ Install plugin…**, or unpack it into
`%LOCALAPPDATA%\sshpilot\plugins\terminal-helper\`.

The plugin is plain Python on top of sshPilot's own GTK, so it should work.
Nobody has tried it yet, though; reports are welcome.

### Coming from "Snippet Terminals"

Before 0.4.0 this plugin was called Snippet Terminals. To switch:

1. Switch the old plugin off.
2. Switch on Terminal Helper and restart sshPilot.

On the first start, Terminal Helper takes over the snippets and the stored
sudo passwords. After that you can remove the old plugin.

### Updating

Pull and run `./scripts/install.sh` again, then restart sshPilot. Plugins are
only loaded at startup.

## Limitations

- sshPilot's built-in snippets can't be read by plugins, so this plugin keeps
  its own list (`snippets.json` in the plugin's data folder).
- Sidebar groups can't be read by plugins either, so hosts are picked one by
  one.
- The rail button and typing into a tab use sshPilot internals that are not
  part of the plugin API. If an sshPilot update moves them:
  - the rail button disappears (the list stays under **Tools ▸ Snippets**),
  - the password is no longer typed; copy it by right-click instead.

  Details are in [docs/how-it-works.md](docs/how-it-works.md).
- Only SSH tabs opened by sshPilot are watched, not local terminals.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/pytest
```

The tests cover the prompt detection, the watching of tabs, the snippet store,
the run logic, the data takeover and the translations, all without sshPilot
or GTK.

`./scripts/package.sh` builds the release assets: `dist/terminal-helper.zip`
and its `.sha256`.

A debug log is written to `plugin-data/terminal-helper/debug.log` in
sshPilot's data folder. It never contains passwords.

## License

[GPL-3.0-or-later](LICENSE), like sshPilot itself.
