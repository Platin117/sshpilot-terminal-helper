"""Load the plugin package without sshPilot installed (a stub API stands in)."""
import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent / "plugin"

_api = types.ModuleType("sshpilot.plugins.api")
_api.PluginContext = object
_api.Events = types.SimpleNamespace(APP_STARTED="app_started", CONNECTION_DELETED="connection_deleted")
_api.SshPilotPlugin = type("SshPilotPlugin", (), {})
for name in ("sshpilot", "sshpilot.plugins"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["sshpilot.plugins.api"] = _api

_spec = importlib.util.spec_from_file_location(
    "snippet_terminals", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
plugin = importlib.util.module_from_spec(_spec)
sys.modules["snippet_terminals"] = plugin
_spec.loader.exec_module(plugin)

from snippet_terminals import runner, store, sudo_watch  # noqa: E402,F401
