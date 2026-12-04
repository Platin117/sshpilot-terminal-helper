from types import SimpleNamespace as NS

from conftest import migrate


def test_copies_old_snippets_once(tmp_path):
    old = tmp_path / "plugin-data" / "snippet-terminals"
    old.mkdir(parents=True)
    (old / "snippets.json").write_text('{"snippets": []}')
    new = tmp_path / "plugin-data" / "terminal-helper"
    assert migrate.copy_snippets(str(new))
    assert (new / "snippets.json").read_text() == '{"snippets": []}'
    assert not migrate.copy_snippets(str(new))       # never overwrites


def test_moves_passwords_and_remembers_it():
    old = {"sudo:web": "a", "sudo:*default*": "d"}
    new, settings, deleted = {"sudo:db": "keep"}, {}, []
    client = NS(get_plugin_secret=lambda pid, k: old.get(k) if pid == "snippet-terminals" else None,
                delete_plugin_secret=lambda pid, k: deleted.append(k) or old.pop(k, None))
    ctx = NS(daemon_client=lambda: client,
             secrets=NS(get=new.get, set=new.__setitem__),
             settings=NS(get=lambda k, d=None: settings.get(k, d), set=settings.__setitem__))
    moved = migrate.move_passwords(ctx, ["web", "db"], lambda n: f"sudo:{n}",
                                   "sudo:*default*", lambda _m: None)
    assert moved == 2
    assert new == {"sudo:db": "keep", "sudo:web": "a", "sudo:*default*": "d"}
    assert old == {} and sorted(deleted) == ["sudo:*default*", "sudo:web"]
    assert migrate.move_passwords(ctx, ["web"], lambda n: f"sudo:{n}",
                                  "sudo:*default*", lambda _m: None) == 0
