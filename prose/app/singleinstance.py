"""One prose at a time on Windows and Linux, as on a Mac (where a document double-clicked while prose
runs comes to it as an Apple event: macopen.py). A prose that starts while another is running hands
that one the document it was started with (or just brings it forward) and closes; the one running
opens it in a window of its own, or brings forward the window it's open in.

The running prose listens on 127.0.0.1, at a port it writes with a random key in
<settings>/instance.json (only this account can read it); a message without the key is ignored."""
from __future__ import annotations

import json
import os
import secrets
import socketserver
import socket
import threading

from .. import constants


def _path() -> str:
    return os.path.join(constants.SETTINGS_DIR, "instance.json")


def hand_over(paths: list[str], timeout: float = 2.0) -> bool:
    """These documents sent to a prose already running: True if one took them (this prose then
    closes); False if none is running (or it doesn't answer)."""
    try:
        with open(_path(), encoding="utf-8") as fh:
            info = json.load(fh)
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=timeout) as s:
            s.sendall(json.dumps({"key": info["key"], "open": [os.path.abspath(p) for p in paths]}).encode("utf-8") + b"\n")
            s.settimeout(timeout)
            reply = s.makefile("r", encoding="utf-8").readline()
        return reply.strip() == "ok"
    except (OSError, ValueError, KeyError, TypeError):
        return False


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            msg = json.loads(self.rfile.readline(1 << 20) or b"{}")
        except ValueError:
            return
        if not isinstance(msg, dict) or not secrets.compare_digest(str(msg.get("key", "")), self.server.key):
            return
        self.wfile.write(b"ok\n")
        self.wfile.flush()
        paths = [p for p in msg.get("open") or [] if isinstance(p, str)]
        try:
            self.server.on_open(paths)
        except Exception as exc:   # noqa: BLE001 (the other prose is already gone)
            print(f"Couldn't open what another prose handed over: {exc}", flush=True)


def listen(on_open) -> socketserver.ThreadingTCPServer | None:
    """Answer proses started later (in the background): on_open(paths) for each. None if it can't."""
    try:
        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler)
    except OSError:
        return None
    srv.daemon_threads = True
    srv.key = secrets.token_hex(16)
    srv.on_open = on_open
    try:
        os.makedirs(constants.SETTINGS_DIR, exist_ok=True)
        tmp = f"{_path()}.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"port": srv.server_address[1], "key": srv.key, "pid": os.getpid()}, fh)
        os.replace(tmp, _path())
    except OSError:
        srv.server_close()
        return None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def release(srv) -> None:
    """Quitting: instance.json goes if it's still this prose's, and the listening stops."""
    try:
        with open(_path(), encoding="utf-8") as fh:
            mine = json.load(fh).get("pid") == os.getpid()
        if mine:   # (once it's closed: Windows can't remove a file that's open)
            os.remove(_path())
    except (OSError, ValueError):
        pass
    try:
        srv.shutdown()
        srv.server_close()
    except OSError:
        pass
