from conftest import sudo_watch as sw


def test_english_prompt_at_end():
    assert sw.waiting_for_password("$ sudo whoami\r\n[sudo] password for chris: ")


def test_german_prompt_with_colours():
    text = "\x1b[32mchris@dev\x1b[0m:~$ sudo ls\r\n[sudo] Passwort für chris: "
    assert sw.waiting_for_password(text)


def test_sudo_rs_prompt():
    assert sw.waiting_for_password("$ sudo whoami\r\n[sudo: authenticate] Password: ")


def test_prompt_no_longer_last_line():
    assert not sw.waiting_for_password("[sudo] password for chris: \r\nroot\r\n$ ")


def test_ordinary_colon_line_is_no_prompt():
    assert not sw.waiting_for_password("Reading package lists: ")


def _stream(r, *chunks):
    for c in chunks:
        r.feed(c)


def test_answers_once_per_prompt():
    r = sw.SudoResponder()
    _stream(r, "$ sudo whoami\r\n", "[sudo: authenticate] ", "Password: ")
    assert r.should_answer()
    r.mark_answered()
    assert not r.should_answer()            # nothing new since the answer
    _stream(r, "\r\nroot\r\n$ ")
    assert not r.should_answer()
    _stream(r, "sudo -k; sudo id\r\n[sudo] password for chris: ")
    assert r.should_answer()                # a new, second prompt


def test_gives_up_after_wrong_password():
    r = sw.SudoResponder()
    r.feed("[sudo] password for chris: ")
    r.mark_answered()
    r.feed("\r\nSorry, try again.\r\n[sudo] password for chris: ")
    assert not r.should_answer()
    assert r.gave_up


def test_sudo_rs_wrong_password():
    r = sw.SudoResponder()
    r.feed("[sudo: authenticate] Password: ")
    r.mark_answered()
    r.feed("\r\nsudo: Authentication failed, try again.\r\n[sudo: authenticate] Password: ")
    assert not r.should_answer()


def test_german_wrong_password():
    r = sw.SudoResponder()
    r.feed("[sudo] Passwort für chris: ")
    r.mark_answered()
    r.feed("\r\nEntschuldigung, versuchen Sie es noch einmal.\r\n[sudo] Passwort für chris: ")
    assert not r.should_answer()


def test_carriage_return_rewrite():
    assert sw.last_line("progress 10%\rprogress 100%\r\n") == "progress 100%"
