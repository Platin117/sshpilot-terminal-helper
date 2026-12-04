import json

from conftest import store


def make(tmp_path):
    return store.SnippetStore(str(tmp_path / "snippets.json"))


def test_roundtrip_and_sorting(tmp_path):
    s = make(tmp_path)
    s.put(store.Snippet(name="updates", command="sudo apt update", hosts=["b", "a"]))
    s.put(store.Snippet(name="Disk", command="df -h", hosts=["a"], sudo=False))
    again = make(tmp_path)
    assert [x.name for x in again.all()] == ["Disk", "updates"]
    assert again.all()[1].hosts == ["b", "a"]          # order kept as chosen
    assert again.all()[0].sudo is False


def test_put_replaces_by_id(tmp_path):
    s = make(tmp_path)
    snip = store.Snippet(name="x", command="true", hosts=["a"])
    s.put(snip)
    s.put(store.Snippet(name="y", command="false", hosts=["a"], id=snip.id))
    assert [(x.name, x.command) for x in s.all()] == [("y", "false")]


def test_delete_and_forget_host(tmp_path):
    s = make(tmp_path)
    one = store.Snippet(name="one", command="id", hosts=["a", "b"])
    s.put(one)
    s.forget_host("a")
    assert s.get(one.id).hosts == ["b"]
    assert s.delete(one.id) and s.all() == []


def test_search(tmp_path):
    s = make(tmp_path)
    s.put(store.Snippet(name="Updates", command="apt upgrade", hosts=["web01"]))
    s.put(store.Snippet(name="Disk", command="df -h", hosts=["db"]))
    assert [x.name for x in s.search("WEB")] == ["Updates"]
    assert [x.name for x in s.search("df")] == ["Disk"]


def test_broken_file_is_kept_aside(tmp_path):
    path = tmp_path / "snippets.json"
    path.write_text("{ not json")
    s = store.SnippetStore(str(path))
    assert s.all() == []
    assert (tmp_path / "snippets.json.broken").exists()


def test_invalid_entries_are_skipped(tmp_path):
    path = tmp_path / "snippets.json"
    path.write_text(json.dumps({"snippets": [{"name": "", "command": "x"},
                                             {"name": "ok", "command": "id",
                                              "hosts": ["a", "a"]}]}))
    s = store.SnippetStore(str(path))
    assert [(x.name, x.hosts) for x in s.all()] == [("ok", ["a"])]


def test_listeners_are_told(tmp_path):
    s = make(tmp_path)
    calls = []
    unsubscribe = s.subscribe(lambda: calls.append(1))
    s.put(store.Snippet(name="x", command="id", hosts=["a"]))
    unsubscribe()
    s.put(store.Snippet(name="y", command="id", hosts=["a"]))
    assert calls == [1]


def test_summary():
    assert store.Snippet(name="x", command="id", hosts=["a", "b", "c", "d"]).summary() \
        == "4 Hosts: a, b, c +1"
