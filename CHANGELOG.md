# Changelog

## 0.3.0 — first public release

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
