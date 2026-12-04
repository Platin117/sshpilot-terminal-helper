# How it works

Notes for whoever maintains this plugin, written against sshPilot 6.5.5
(plugin API 1).

## Official API used

| Need | API |
|---|---|
| Right-click entries | `ctx.ui.register_connection_action` |
| Settings page (gear) | first `ctx.ui.register_page(add_menu_item=False)` |
| Tools ▸ Snippets page | `ctx.ui.register_page` (at `APP_STARTED`) |
| Settings | `ctx.settings` (`sudo_all_tabs`, `snippets`) |
| Host list | `ctx.list_connections()` (SSH connections only) |
| Passwords | `ctx.secrets` (`sudo:<nickname>`, `sudo:*default*`) |
| Snippet file | `ctx.data_dir/snippets.json` |
| Open a tab with a command | `ctx.open_command_terminal(nickname, cmd, title=…)` |
| Find the new tab | `ctx.list_sessions()` before/after |
| Events | `APP_STARTED` (rail button, settings), `CONNECTION_DELETED` (drop host from snippets), `SESSION_OPENED`/`SESSION_CLOSED` (watch every tab), `APP_SHUTDOWN` |

## Internals used, and why

- **Following a tab's output**: `ctx.daemon_client().subscribe_terminal(session_id, cb)`.
  `ctx.read_terminal` fails in 6.5.5 (`terminal.replay` is sent with
  `after_sequence=None`, which the client turns into `int(None)`), and polling
  a full replay would be expensive anyway. The subscription is push-based.
- **Typing into a tab**: the tab widget's `feed_child_data`, found through
  `ctx._host._terminal_widgets[session_id]`. `ctx.send_terminal` asks the
  daemon for a *second* input attachment, which takes input ownership away
  from the tab ("The terminal input was rejected" in the log) — the user
  can't type any more. If the widget can't be found, nothing is typed.
- **SSH password as sudo fallback**: `daemon_client().reveal_connection_password(id)`,
  the same protected call the connection editor uses for "show password".
- **Rail button**: `window.view_rail`, `window._sidebar_view_stack`,
  `window._view_rail_buttons` (see `plugin/rail.py`). The plugin adds a third
  stack page and hides the connection-list toolbar while it is shown, like
  sshPilot does for its Configuration view.
- **sshPilot's own PTY auto-fill** (`pty_prompt`/`pty_response` of
  `open_command_terminal`) is skipped for daemon-backed SSH tabs, so the
  plugin does its own prompt detection (`plugin/sudo_watch.py`).

## Tab command

`<command>; exec "${SHELL:-/bin/sh}" -l` — the command runs, then the tab
becomes a login shell instead of closing.

## sudo prompt detection

Last non-empty line of the cleaned output (ANSI sequences and carriage-return
rewrites removed) matching `[sudo] …:` or `[sudo: …] …:` (sudo-rs). After an
answer the buffer is cleared, so a prompt is answered once; a "Sorry, try
again" / "Authentication failed" (EN/DE) after an answer ends a snippet
tab's watch; in the all-tabs watch (`plugin/tabwatch.py`) it is reported and
the next prompt is offered again.
Before typing, the prompt is checked again, so a password is never typed onto
a command line.

## Watching every tab

`plugin/tabwatch.py` keeps one persistent `SudoWatch` per open SSH session:
all sessions from `ctx.list_sessions()` when switched on, then
`SESSION_OPENED`/`SESSION_CLOSED`. The output callback only buffers; the
check is skipped unless the tail of the buffer contains a `:`. The password
is fetched only once a prompt is seen. Snippet tabs are not watched twice:
when the all-tabs helper is on, the snippet run does not start its own watch.

## Takeover from the old id

Up to 0.3.0 the id was `snippet-terminals`. `plugin/migrate.py` copies
`plugin-data/snippet-terminals/snippets.json` if the new one is missing, and
moves the old id's secrets with the daemon's `get_plugin_secret` /
`delete_plugin_secret` once (flag `migrated_from_snippet_terminals` in the
settings). Remove it in a later version.

## Confirmation inside the tab

`plugin/tabprompt.py` adds a bar to `TerminalWidget.overlay` (the
Gtk.Overlay sshPilot uses for its "connecting" screen) and sets
`needs_attention` on the tab's `Adw.TabPage` (found through
`root.tab_view`). Without an overlay the plugin falls back to an
`Adw.AlertDialog`.
