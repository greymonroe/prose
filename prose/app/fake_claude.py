"""A stand-in for Claude Code for the tests and the editor self-test (api.selftest_claude): reads the
passage from the prompt and sends it back without the word "very" (a follow-up: without "really"
too), as `claude -p --output-format stream-json` would report it. It keeps the passage in its
folder by conversation, as Claude Code keeps the conversation. Never used outside the tests.
A request with "drop the citation" in it: the passage back without its first placeholder.
Answering a comment: a <reply>, and the passage without "very" when the comment mentions it."""
import json
import os
import re
import sys

args = sys.argv[1:]
prompt = args[args.index("-p") + 1] if "-p" in args else ""
out = lambda e: print(json.dumps(e), flush=True)   # noqa: E731
resume = args[args.index("--resume") + 1] if "--resume" in args else None
sid = resume or "selftest-session"
keep = os.path.join(os.getcwd(), f"fake-{sid}.txt")
out({"type": "system", "subtype": "init", "session_id": sid, "cwd": os.getcwd(), "tools": [], "mcp_servers": []})
if resume:
    with open(keep, encoding="utf-8") as fh:
        passage = fh.read()
else:
    m = re.search(r"The passage:\n<passage>\n(.*?)\n</passage>", prompt, re.S)
    passage = m.group(1) if m else ""
    with open(keep, "w", encoding="utf-8") as fh:
        fh.write(passage)
words = ["very", "really"] if resume else ["very"]
new = passage
for w in words:
    new = re.sub(rf"(?:<i>)?\b{w}\b(?:</i>)? ", "", new)
if "drop the citation" in prompt:
    new = re.sub(r" ?⟦1⟧", "", new, count=1)
system = args[args.index("--append-system-prompt") + 1] if "--append-system-prompt" in args else ""
comment = re.search(r"The comment, on the words “[^”]*”:\n- [^:]+: (.*)", prompt)
if "answering a comment" in system and not resume:
    # A comment asking about "very": answered and done; any other: answered, the text left
    if comment and "very" in comment.group(1) and "can't be changed" not in prompt:
        reply = f"<reply>Took out 'very', as you asked.</reply>\n<passage>\n{new}\n</passage>"
    else:
        reply = "<reply>The rates are per site per generation; the text says so already.</reply>"
elif not passage:
    reply = "There's no passage here to change."
else:
    reply = f"Took out {' and '.join(repr(w) for w in words)}.\n<passage>\n{new}\n</passage>"
out({"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}})
out({"type": "result", "subtype": "success", "is_error": False, "result": reply, "session_id": sid, "total_cost_usd": 0.0})
