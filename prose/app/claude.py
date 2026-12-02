"""Claude rewrites a passage of the document; the editor puts its version in as tracked changes by
"Claude" (editor/src/claude.js, claudepane.js).

prose doesn't talk to Claude itself: it starts Claude Code (`claude -p`, the person's own
installation and sign-in), reads its reply as it comes (--output-format stream-json) and passes it
to the editor, which asks a few times a second (api.claude_poll). A follow-up continues the same
conversation (--resume). Claude gets no tools at all (--tools ""): it reads nothing on the computer,
runs nothing and writes nothing; the passage is in the prompt and its version is the reply. Nor
does it get the person's MCP servers (--strict-mcp-config).

The passage comes as text with its formatting as a few tags and each citation, cross-reference or
equation as a placeholder ⟦n⟧; the editor refuses a reply that drops, repeats or invents one, or
that types a citation, whatever Claude was told here.

Mostly mosaic's app/claude.py (finding Claude Code, reading its stream, Stop). `PROSE_CLAUDE` names
the program to run instead of `claude` (the tests' stand-in, fake_claude.py).
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

from ..constants import CACHE_DIR

SYSTEM = """You are helping a scientist edit their own manuscript in prose, a word processor. They \
selected a passage and asked for a change. Your version goes back into the document as tracked \
changes under the name "Claude", which they accept or reject one by one.

Rules:
- Change only what was asked. Keep the author's meaning, terms, numbers, units and claims. Never add \
a fact, number, result, species, method or claim that isn't in the passage.
- ⟦n⟧ placeholders stand for citations, cross-references, equations and line breaks. Keep each one \
exactly once, beside the words it belongs to. Never add, remove, merge or invent one, and never write \
a citation as text (no author and year, no numbers in brackets): citations are the author's to make. \
If the request needs a citation added or changed, say so and leave that to them.
- Formatting is shown as tags: <i> <b> <sup> <sub> <sc> <u>. Keep them on the words that have them, \
and use them for new words that need them (species and gene names in italics). No other tags, no \
Markdown, and write & < > as &amp; &lt; &gt;.
- Keep the same number of paragraphs, in the same order.
- You have no tools and see only what's given here. If the request can't be done with that, say so \
and send the passage back unchanged.
- A changed passage goes back whole, in this form, with nothing after </passage>:
<passage>
<p>first paragraph</p>
<p>second paragraph</p>
</passage>
In a follow-up, send the whole passage again, as it should now read in full, starting from the \
original passage you were first given."""

# What the reply holds: a passage rewritten as asked, or a comment answered
FORMAT = {
    "edit": """Reply with at most two short sentences on what you changed, then the whole passage.""",
    "comment": """This time you are answering a comment someone left on the passage (a co-author's, a \
reviewer's, or the author's own note). Reply with <reply>one to three sentences for the comment \
thread</reply>, written to the commenter: what you changed and why, or, when the text shouldn't \
change (a question, praise, a decision only the author can make, a citation to add or check, \
data you don't have), the answer or what the author needs to do. Then, only if the text should \
change, the whole passage. No <passage> when nothing in the text changes.""",
}


def find_claude() -> str | None:
    """Claude Code's program: PROSE_CLAUDE, the PATH, or where its installers put it (an app
    started from the Finder or the Start menu has a short PATH)."""
    env = os.environ.get("PROSE_CLAUDE")
    if env:
        return env if os.path.exists(env) else shutil.which(env)
    found = shutil.which("claude")
    if found:
        return found
    home = os.path.expanduser("~")
    if os.name == "nt":
        appdata = os.environ.get("APPDATA", "")
        cands = [os.path.join(home, ".local", "bin", "claude.exe"), os.path.join(appdata, "npm", "claude.cmd"),
                 os.path.join(home, ".claude", "local", "claude.exe")]
    else:
        cands = [os.path.join(home, ".local", "bin", "claude"), os.path.join(home, ".claude", "local", "claude"),
                 "/opt/homebrew/bin/claude", "/usr/local/bin/claude", os.path.join(home, ".npm-global", "bin", "claude"),
                 os.path.join(home, ".bun", "bin", "claude")]
    return next((c for c in cands if os.path.isfile(c) and os.access(c, os.X_OK)), None)


def tool_env(program: str) -> dict:
    """Claude Code's environment: its own folder on the PATH (an app's PATH hasn't it)."""
    env = dict(os.environ)
    extra = [os.path.dirname(program)]
    if os.name != "nt":
        extra += ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin")]
    have = env.get("PATH", "").split(os.pathsep)
    env["PATH"] = os.pathsep.join(have + [d for d in extra if d and d not in have and os.path.isdir(d)])
    env.pop("CLAUDECODE", None)   # (prose started from inside a Claude Code session)
    return env


def work_dir() -> str:
    """Where Claude runs: a folder of prose's own (Claude Code keeps its conversations by folder, so
    a follow-up has to start in the same one). Claude reads nothing in it."""
    d = os.path.join(CACHE_DIR, "claude")
    os.makedirs(d, exist_ok=True)
    return d


def build_prompt(ctx: dict, request: str) -> str:
    """The first message: what the document is, the paragraphs around the passage, the passage,
    its placeholders, and the request."""
    lines = []
    what = "a manuscript"
    if ctx.get("journal"):
        what += f" for {ctx['journal']}"
    lines.append(f"The document: {what}" + (f", titled “{ctx['title']}”." if ctx.get("title") else "."))
    if ctx.get("section"):
        lines.append(f"The passage is in its {ctx['section']} section.")
    if ctx.get("before"):
        lines.append("\nWhat comes just before (to read, not to change):\n" + "\n\n".join(ctx["before"]))
    paras = ctx.get("paras") or []
    lines.append("\nThe passage:\n<passage>")
    for p in paras:
        tag = "<p kind=\"heading\">" if p.get("kind") == "heading" else "<p>"
        lines.append(f"{tag}{p.get('text', '')}</p>")
    lines.append("</passage>")
    if ctx.get("after"):
        lines.append("\nWhat comes just after (to read, not to change):\n" + "\n\n".join(ctx["after"]))
    if ctx.get("atoms"):
        lines.append("\nIts placeholders:\n" + "\n".join(f"- {a}" for a in ctx["atoms"]))
    c = ctx.get("comment")
    if c:
        lines.append(f"\nThe comment, on the words “{c.get('on', '')}”:")
        for m in c.get("thread") or []:
            lines.append(f"- {m.get('author') or 'Someone'}: {m.get('text', '')}")
        if c.get("readonly"):
            lines.append("The passage has tracked changes in it now, so it can't be changed: reply only, no <passage>.")
    lines.append(f"\nThe request: {request.strip()}")
    return "\n".join(lines)


class ClaudeRun:
    """One `claude -p` run, read as it goes. state(since) gives what happened after event `since`;
    `reply` is Claude's last message whole (the editor reads the passage from it)."""

    def __init__(self, cmd: list[str], cwd: str, env: dict):
        self.id = uuid.uuid4().hex[:12]
        self.events: list[dict] = []
        self.status = "running"      # running, done, error, stopped
        self.session_id: str | None = None
        self.reply = ""
        self.cost: float | None = None
        self._lock = threading.Lock()
        self._changed = threading.Condition(self._lock)   # (a new step, or the end: claude_poll waits for it)
        self._stderr: list[str] = []
        self._replied = False
        kw: dict = {}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            kw["start_new_session"] = True
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1, **kw)
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._read_err, daemon=True).start()

    def _add(self, kind: str, text: str) -> None:
        with self._lock:
            self.events.append({"kind": kind, "text": text, "t": time.time()})
            self._changed.notify_all()

    def _read_err(self) -> None:
        for line in self.proc.stderr:
            self._stderr.append(line)
            del self._stderr[:-40]

    def _read(self) -> None:
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            try:
                self._take(ev)
            except Exception as exc:   # noqa: BLE001 (an event of a shape not known: shown, not fatal)
                self._add("note", f"(couldn't read a step: {exc})")
        code = self.proc.wait()
        with self._lock:
            self._changed.notify_all()
            if self.status == "running":
                if code == 0 and self._replied:
                    self.status = "done"
                else:
                    self.status = "error"
                    said = "".join(self._stderr).strip()
                    self.events.append({"kind": "error", "t": time.time(),
                                        "text": said.splitlines()[-1] if said else f"Claude stopped (exit code {code})"})

    def _take(self, ev: dict) -> None:
        t = ev.get("type")
        if ev.get("session_id"):
            self.session_id = ev["session_id"]
        if t == "assistant":
            for c in ev.get("message", {}).get("content", []):
                if c.get("type") == "text" and c.get("text", "").strip():
                    self.reply = c["text"]
        elif t == "result":
            self._replied = True
            self.cost = ev.get("total_cost_usd")
            if ev.get("result"):
                self.reply = ev["result"]
            if ev.get("is_error"):
                with self._lock:
                    self.status = "error"
                self._add("error", str(ev.get("result") or ev.get("subtype") or "Claude stopped with an error"))
            else:
                self._add("reply", self.reply)

    def stop(self) -> None:
        with self._lock:
            if self.status != "running":
                return
            self.status = "stopped"
            self._changed.notify_all()
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True)
            else:
                os.killpg(self.proc.pid, signal.SIGTERM)
        except (OSError, subprocess.SubprocessError):
            self.proc.terminate()

    def state(self, since: int = 0, wait: float = 0.0) -> dict:
        """What happened after event `since`; wait: up to that many seconds for something to."""
        with self._lock:
            if wait > 0:
                self._changed.wait_for(lambda: len(self.events) > since or self.status != "running", timeout=wait)
            return {"status": self.status, "events": self.events[since:], "next": len(self.events),
                    "session_id": self.session_id, "reply": self.reply if self.status == "done" else "", "cost": self.cost}


def command(program: str, prompt: str, session_id: str | None = None, model: str = "", mode: str = "edit") -> list[str]:
    if prompt.startswith("-"):
        prompt = "The request: " + prompt   # (not taken for an option)
    cmd = [program, "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--tools", "", "--strict-mcp-config", "--append-system-prompt", SYSTEM + "\n\n" + FORMAT.get(mode, FORMAT["edit"])]
    if session_id:
        cmd += ["--resume", session_id]
    if model:
        cmd += ["--model", model]
    return cmd


def start(ctx: dict, request: str, session_id: str | None = None, model: str = "", mode: str = "edit") -> ClaudeRun:
    """Start Claude on a passage. ctx: from the editor (claudepane.js). A session_id continues that
    conversation (the request alone is sent)."""
    program = find_claude()
    if not program:
        raise RuntimeError("Claude Code isn't installed (or prose can't find it)")
    if session_id:
        prompt = (f"Follow-up: {request.strip()}\n\nIf the text should change, send the whole passage again as it "
                  "should now read, revised from the original passage, with <passage> and <p> as before."
                  + (" Put what's for the comment thread in <reply>." if mode == "comment" else ""))
    else:
        prompt = build_prompt(ctx, request)
    return ClaudeRun(command(program, prompt, session_id, model, mode), work_dir(), tool_env(program))
