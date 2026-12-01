"""Spelling on the Mac: prose checks every paragraph with the Mac's own checker (its dictionary, and
the words you've taught your Mac), rather than WebKit's spell-checking while typing, which doesn't
run in prose's window. The misspelled words come back in UTF-16 code units, as the editor counts a
paragraph's characters (an emoji is two)."""
import sys

import pytest


def words(text, ranges):
    u = text.encode("utf-16-le")
    return [u[2 * a:2 * b].decode("utf-16-le") for a, b in ranges]


@pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's spelling checker")
def test_check_finds_misspelled_words(monkeypatch):
    from prose.app import macspell, mactitle
    monkeypatch.setattr(mactitle, "on_main", lambda fn, timeout=5.0: fn())   # (no app here: this thread is the main one)
    text = "We recieve \U0001F333 seperate samples, definately."
    got = macspell.check([text, "", "All good here."], "en-US")
    assert words(text, got[0]) == ["recieve", "seperate", "definately"]
    assert got[1] == [] and got[2] == []
    assert macspell.check(["Colour"], "en-GB") == [[]], "the dialect's own dictionary"
    assert macspell.check(["recieve"], "xx-YY") == [[[0, 7]]], "a dictionary the Mac hasn't: its own guess"


def test_off_the_mac_no_answer(monkeypatch):
    from prose.app import api
    monkeypatch.setattr(api.sys, "platform", "linux")
    assert api.Api.spelling_check(None, ["recieve"]) is None, "Harper's spelling there (grammar.js)"


def test_the_documents_english_is_the_macs_base_language_when_it_lists_no_us_english():
    from prose.app.macspell import mac_language
    have = ["en", "en_GB", "en_AU", "fr"]
    assert mac_language("en-US", have) == "en", "the Mac lists its US English as plain en"
    assert mac_language("en-GB", have) == "en_GB"
    assert mac_language("de-DE", have) is None, "none of it: the Mac's own guess"
    assert mac_language(None, have) is None


@pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's spelling checker")
def test_teh_is_flagged_in_us_english(monkeypatch):
    from prose.app import macspell, mactitle
    monkeypatch.setattr(mactitle, "on_main", lambda fn, timeout=5.0: fn())
    text = "Teh samples arrived."
    assert words(text, macspell.check([text], "en-US")[0]) == ["Teh"], "(the Mac's own guess, without a language, took it for a word)"
    assert macspell.spelling("Teh", "en-US")["misspelled"] is True
    assert "The" in macspell.spelling("Teh", "en-US")["guesses"]
