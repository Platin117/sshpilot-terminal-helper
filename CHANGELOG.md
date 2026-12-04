# Changelog

## 0.4.0

### Added

- **New name: Terminal Helper** (id `terminal-helper`, was
  `snippet-terminals`). On the first start the plugin takes over the
  snippets and stored sudo passwords of Snippet Terminals.
- **sudo helper in every SSH tab**, not only in snippet tabs. Each tab is
  watched for as long as it is open. The password is looked up only when a
  prompt appears and typed only after you confirm.
- **The confirmation sits in the tab that asks**: a small bar at the top of
  that terminal, and the tab gets an attention mark. Several tabs can ask at
  once, and you can still switch tabs. (Falls back to a dialog if sshPilot's
  tab layout changes.)
- **Own sudo passwords are optional** (off by default): normally the SSH
  password sshPilot stores is used. Switch them on in the settings to get
  *Set sudo password…* back in the right-click menu.
- **Settings page** (the gear in Preferences ▸ Plugins): switch the sudo
  helper (at once) and the snippets (after a restart) on or off.
- **English user interface.** The plugin follows the system language:
  German on a German system, English everywhere else.
- **Its own icon**: curly braces `{ }` in the view rail instead of a list.
- **Ready for sshPilot's plugin browser**: releases carry
  `terminal-helper.zip` and its `.sha256`.

### Changed

- A snippet opens all its tabs at once instead of one after another.

- The `filesystem` permission is gone: the plugin only writes into its own
  data folder.
- After a wrong password, the next sudo prompt is offered again instead of
  giving up on the tab.
- Running snippets stop watching for sudo when sshPilot shuts down.
- If the tab's own input can't be reached, the password is not typed at all
  (instead of taking the keyboard away from the tab).

## 0.3.0 — first public release (as Snippet Terminals)


### Added

- **Snippets**: a list in the sidebar, opened from a button in the view rail
  (and under Tools ▸ Snippets). Search, ▶ run, ⏹ stop, edit, delete.
- **One terminal tab per host** for a snippet, opened one after another; the
  tab stays a login shell after the command.
- **sudo password per host**: right-click → copy (clipboard cleared after
  30 s) or set; optional default for all hosts; sshPilot's stored SSH
  password is used when a host has no sudo password of its own.
- **sudo prompt auto-fill with confirmation** in snippet tabs: type + Enter,
  type only, or cancel. Detects sudo (EN/DE) and sudo-rs prompts, stops after
  a wrong password, never types once the prompt is gone.
