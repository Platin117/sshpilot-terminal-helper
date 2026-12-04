"""Load the plugin package without sshPilot installed (a stub API stands in)."""
import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent / "plugin"

_api = types.ModuleType("sshpilot.plugins.api")
_api.PluginContext = object
_api.Events = types.SimpleNamespace(APP_STARTED="app_started", CONNECTION_DELETED="connection_deleted", APP_SHUTDOWN="app_shutdown", SESSION_OPENED="session_opened", SESSION_CLOSED="session_closed")
_api.SshPilotPlugin = type("SshPilotPlugin", (), {})
for name in ("sshpilot", "sshpilot.plugins"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["sshpilot.plugins.api"] = _api

_spec = importlib.util.spec_from_file_location(
    "terminal_helper", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
plugin = importlib.util.module_from_spec(_spec)
sys.modules["terminal_helper"] = plugin
_spec.loader.exec_module(plugin)

from terminal_helper import migrate, runner, store, sudo_watch, tabwatch  # noqa: E402,F401
