import importlib

from conftest import plugin  # noqa: F401  (loads the package)
import terminal_helper.i18n as i18n


def _reload(monkeypatch, lang):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", lang)
    return importlib.reload(i18n)


def test_english_by_default(monkeypatch):
    m = _reload(monkeypatch, "en_US.UTF-8")
    assert m.t("sudo-Passwort für {host} gelöscht", host="web") == "sudo password for web deleted"


def test_german_when_system_is_german(monkeypatch):
    m = _reload(monkeypatch, "de_DE.UTF-8")
    assert m.t("Abbrechen") == "Abbrechen"


def test_every_placeholder_survives_translation():
    import re
    for de, en in i18n.EN.items():
        assert set(re.findall(r"{(\w+)}", de)) == set(re.findall(r"{(\w+)}", en)), de
