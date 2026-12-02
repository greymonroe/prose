"""Claude rewriting a passage (prose/app/claude.py): the prompt, Claude Code started with no tools,
its reply read as it comes, a follow-up in the same conversation, Stop; against the stand-in
(fake_claude.py), never the real Claude."""
import os
import sys
import time

import pytest

from prose.app import claude

FAKE = os.path.join(os.path.dirname(claude.__file__), "fake_claude.py")
CTX = {"title": "Mutation bias in plants", "journal": "Nature", "section": "Introduction",
       "before": ["The paragraph before."], "after": ["The paragraph after."],
       "paras": [{"kind": "paragraph", "text": "Rates are <i>very</i> variable ⟦1⟧."}],
       "atoms": ["⟦1⟧ a citation: (Monroe et al. 2022)"]}


@pytest.fixture
def fake(tmp_path, monkeypatch):
    if os.name == "nt":
        prog = tmp_path / "claude.bat"
        prog.write_text(f'@"{sys.executable}" "{FAKE}" %*\r\n')
    else:
        prog = tmp_path / "claude"
        prog.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@"\n')
        prog.chmod(0o755)
    monkeypatch.setenv("PROSE_CLAUDE", str(prog))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(claude, "work_dir", lambda: str(work))
    return prog


def finish(run, limit=20.0):
    end = time.monotonic() + limit
    st = run.state()
    while st["status"] == "running" and time.monotonic() < end:
        st = run.state(0, wait=0.5)
    return st


def test_prompt_has_the_passage_its_placeholders_and_the_request():
    p = claude.build_prompt(CTX, "make it shorter")
    assert "a manuscript for Nature, titled “Mutation bias in plants”" in p
    assert "The passage:\n<passage>\n<p>Rates are <i>very</i> variable ⟦1⟧.</p>\n</passage>" in p
    assert "- ⟦1⟧ a citation" in p
    assert "(to read, not to change):\nThe paragraph before." in p
    assert p.endswith("The request: make it shorter")


def test_command_gives_claude_no_tools_and_no_mcp_servers():
    cmd = claude.command("/bin/claude", "make it shorter", model="haiku")
    i = cmd.index("--tools")
    assert cmd[i + 1] == ""
    assert "--strict-mcp-config" in cmd and cmd[cmd.index("--model") + 1] == "haiku"
    assert "--resume" not in cmd
    assert claude.command("/bin/claude", "-x")[2] == "The request: -x"   # (never taken for an option)


def test_a_run_and_a_follow_up(fake):
    run = claude.start(CTX, "make it shorter")
    st = finish(run)
    assert st["status"] == "done", st
    assert st["session_id"] == "selftest-session"
    assert "<p>Rates are variable ⟦1⟧.</p>" in st["reply"]
    assert [e["kind"] for e in st["events"]] == ["reply"]
    again = claude.start({}, "and more", session_id=st["session_id"])
    st2 = finish(again)
    assert st2["status"] == "done" and "Took out 'very' and 'really'" in st2["reply"]


def test_not_installed(monkeypatch, tmp_path):
    monkeypatch.setenv("PROSE_CLAUDE", str(tmp_path / "nowhere"))
    assert claude.find_claude() is None
    with pytest.raises(RuntimeError, match="isn't installed"):
        claude.start(CTX, "x")


@pytest.mark.skipif(os.name == "nt", reason="a shell script stand-in")
def test_stop(tmp_path, monkeypatch):
    slow = tmp_path / "claude"
    slow.write_text("#!/bin/sh\nsleep 30\n")
    slow.chmod(0o755)
    monkeypatch.setenv("PROSE_CLAUDE", str(slow))
    monkeypatch.setattr(claude, "work_dir", lambda: str(tmp_path))
    run = claude.start(CTX, "x")
    run.stop()
    assert run.state(0, wait=2)["status"] == "stopped"
    run.proc.wait(timeout=5)


def test_a_comment_in_the_prompt_and_its_reply_format():
    ctx = dict(CTX, comment={"on": "very variable", "thread": [{"author": "Ann", "text": "Is 'very' needed?"},
                                                               {"author": "Grey", "text": "Probably not."}]})
    p = claude.build_prompt(ctx, "Answer this comment.")
    assert "The comment, on the words “very variable”:\n- Ann: Is 'very' needed?\n- Grey: Probably not." in p
    cmd = claude.command("/bin/claude", p, mode="comment")
    system = cmd[cmd.index("--append-system-prompt") + 1]
    assert "<reply>" in system and "No <passage> when nothing in the text changes" in system
    assert "<reply>" not in claude.command("/bin/claude", p)[claude.command("/bin/claude", p).index("--append-system-prompt") + 1]
    ro = claude.build_prompt(dict(ctx, comment=dict(ctx["comment"], readonly=True)), "x")
    assert "can't be changed: reply only, no <passage>" in ro


def test_a_comment_answered(fake):
    ctx = dict(CTX, comment={"on": "very", "thread": [{"author": "Ann", "text": "Drop 'very'?"}]})
    st = finish(claude.start(ctx, "Answer this comment.", mode="comment"))
    assert st["status"] == "done"
    assert st["reply"].startswith("<reply>Took out 'very', as you asked.</reply>") and "<p>Rates are variable ⟦1⟧.</p>" in st["reply"]
    ctx["comment"]["thread"][0]["text"] = "Per generation?"
    st = finish(claude.start(ctx, "Answer this comment.", mode="comment"))
    assert "<reply>" in st["reply"] and "<passage>" not in st["reply"]
