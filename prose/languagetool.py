"""LanguageTool on this computer, for Grammar & Spelling ▸ Check Thoroughly. The first time, with the
person's go-ahead, LanguageTool and the Java it runs on (Eclipse Temurin's runtime, checked against
its published checksum) are downloaded into prose's settings folder; its n-gram data (counts of how
words go together, for confused words) is a second, optional download. It runs as a server on
127.0.0.1 only while it's wanted, stopped 10 minutes after the last check (and when prose quits),
since it holds about 1 GB of memory. Nothing is sent anywhere else: the text goes to that server."""
from __future__ import annotations

import atexit
import glob
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from . import constants
from .tools import HIDDEN

# (a fixed release, checked against its checksum: languagetool.org publishes none, so it was taken
# from the file itself, 251,998,221 bytes, on 2026-11-14; a new release means a new pair here)
LT_VERSION = "6.6"
LT_URL = f"https://languagetool.org/download/LanguageTool-{LT_VERSION}.zip"
LT_SHA256 = "53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631"
JRE_API = "https://api.adoptium.net/v3/assets/latest/17/hotspot?architecture={arch}&image_type=jre&os={os}&vendor=eclipse"
NGRAM_URL = "https://languagetool.org/download/ngram-data/ngrams-en-20150817.zip"
LT_MB, JAVA_MB, DISK_MB = 252, 43, 550          # (what the downloads come to, for the question asked first)
NGRAM_GB, NGRAM_DISK_GB, NGRAM_NEED_GB = 9.0, 15, 26
IDLE = 600                                      # seconds after the last check before it stops
AGENT = "prose (LanguageTool download)"         # (a plain name: the download sites refuse Python's own)
CHUNK = 40_000                                  # characters in one request at most
JAVA_EXE = "java.exe" if os.name == "nt" else "java"


class Cancelled(Exception):
    pass


def folder() -> str:
    return os.path.join(constants.SETTINGS_DIR, "languagetool")


def _java() -> str | None:
    found = glob.glob(os.path.join(folder(), "jre", "*", "Contents", "Home", "bin", JAVA_EXE)) + \
        glob.glob(os.path.join(folder(), "jre", "*", "bin", JAVA_EXE))
    return found[0] if found else None


def system(plat: str | None = None, machine: str | None = None) -> tuple[str, str]:
    """This computer as Adoptium names it: its system (mac, windows, linux) and its processor
    (aarch64 for Apple silicon and other ARM chips, else x64)."""
    plat = plat or sys.platform
    machine = (machine or platform.machine()).lower()
    name = "mac" if plat == "darwin" else "windows" if plat.startswith("win") else "linux"
    return name, "aarch64" if machine in ("arm64", "aarch64", "armv8", "armv8l", "armv8b") else "x64"


def _jre_package(name: str, arch: str) -> dict:
    """Temurin 17's runtime for this system: {link, checksum, name}. (Windows on ARM, which Temurin
    17 doesn't build for, takes the x64 one: Windows runs it translated.)"""
    for a in dict.fromkeys([arch, "x64"]):
        req = urllib.request.Request(JRE_API.format(arch=a, os=name), headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            found = json.load(resp)
        if found:
            return found[0]["binary"]["package"]
    raise RuntimeError(f"There's no Java download for this computer ({name}, {arch})")


def _unpack(archive: str, dest: str) -> None:
    """A .zip or a .tar.gz unpacked into dest (a new folder)."""
    shutil.rmtree(dest, ignore_errors=True)
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(dest)
    else:
        with tarfile.open(archive) as tf:
            tf.extractall(dest, filter="data")


def _server_jar() -> str | None:
    found = glob.glob(os.path.join(folder(), "LanguageTool-*", "languagetool-server.jar"))
    return sorted(found)[-1] if found else None


def _ngrams() -> str | None:
    d = os.path.join(folder(), "ngrams")
    return d if os.path.isdir(os.path.join(d, "en")) else None


def _size_mb(path: str) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return round(total / 1e6)


def _download(url: str, dest: str, progress, label: str, lo: float, hi: float, sha256: str | None = None) -> None:
    """A file downloaded (to dest), the bar moving from lo to hi as it comes; checked against its
    sha256 when one is known. Stops when the progress is cancelled, leaving no half file."""
    progress.begin(label, lo, hi)
    tmp = dest + ".part"
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            got = 0
            while True:
                block = resp.read(1 << 20)
                if not block:
                    break
                out.write(block)
                h.update(block)
                got += len(block)
                if total:
                    progress.part(got / total, step=f"{label}: {got / 1e6:.0f} of {total / 1e6:.0f} MB")
                if progress.cancelled:
                    raise Cancelled()
        if sha256 and h.hexdigest() != sha256.lower():
            raise RuntimeError(f"{os.path.basename(dest)} didn't download correctly (its checksum doesn't match); try again")
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def status() -> dict:
    """What's installed and running, and the sizes the questions give."""
    free = shutil.disk_usage(os.path.dirname(folder()) if os.path.isdir(os.path.dirname(folder())) else os.path.expanduser("~")).free / 1e9
    installed = bool(_java() and _server_jar())
    return {"installed": installed, "running": SERVER.running(), "ngrams": bool(_ngrams()),
            "installed_mb": _size_mb(folder()) if installed else 0, "free_gb": round(free, 1),
            "lt_mb": LT_MB, "java_mb": JAVA_MB, "disk_mb": DISK_MB,
            "ngram_gb": NGRAM_GB, "ngram_disk_gb": NGRAM_DISK_GB, "ngram_need_gb": NGRAM_NEED_GB}


def install(progress, ngrams: bool = False) -> dict:
    """LanguageTool and its Java into prose's folder (or, with ngrams, the n-gram data). Each part
    goes into place only when it's whole."""
    os.makedirs(folder(), exist_ok=True)
    if ngrams:
        if shutil.disk_usage(folder()).free / 1e9 < NGRAM_NEED_GB:
            raise RuntimeError(f"The n-gram data needs {NGRAM_NEED_GB} GB free while it unpacks")
        z = os.path.join(folder(), "ngrams-en.zip")
        _download(NGRAM_URL, z, progress, "Downloading the n-gram data", 0.0, 0.85)
        progress.begin("Unpacking the n-gram data", 0.85, 1.0)
        tmp = os.path.join(folder(), "ngrams.part")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(tmp)
        os.remove(z)
        os.replace(tmp, os.path.join(folder(), "ngrams"))
        return status()
    if shutil.disk_usage(folder()).free / 1e6 < DISK_MB * 3:
        raise RuntimeError(f"LanguageTool needs about {DISK_MB * 3} MB free while it unpacks")
    # 1. Java (Eclipse Temurin 17, the runtime only), checked against its published checksum
    if not _java():
        pkg = _jre_package(*system())
        # (Windows' comes as a .zip, the others' as a .tar.gz)
        archive = os.path.join(folder(), "jre.zip" if str(pkg.get("name") or pkg["link"]).endswith(".zip") else "jre.tar.gz")
        _download(pkg["link"], archive, progress, "Downloading Java", 0.0, 0.15, sha256=pkg.get("checksum"))
        progress.begin("Unpacking Java", 0.15, 0.2)
        tmp = os.path.join(folder(), "jre.part")
        _unpack(archive, tmp)
        os.remove(archive)
        shutil.rmtree(os.path.join(folder(), "jre"), ignore_errors=True)
        os.replace(tmp, os.path.join(folder(), "jre"))
    # 2. LanguageTool
    if not _server_jar():
        z = os.path.join(folder(), "LanguageTool.zip")
        _download(LT_URL, z, progress, "Downloading LanguageTool", 0.2, 0.9, sha256=LT_SHA256)
        progress.begin("Unpacking LanguageTool", 0.9, 1.0)
        tmp = os.path.join(folder(), "lt.part")
        _unpack(z, tmp)
        os.remove(z)
        for d in os.listdir(tmp):
            os.replace(os.path.join(tmp, d), os.path.join(folder(), d))
        shutil.rmtree(tmp, ignore_errors=True)
    if not (_java() and _server_jar()):
        raise RuntimeError("LanguageTool didn't unpack as expected")
    return status()


class Server:
    """The LanguageTool server: started for a check, stopped IDLE seconds after the last."""

    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.port: int | None = None
        self.lock = threading.RLock()
        self.timer: threading.Timer | None = None
        self.url: str | None = os.environ.get("PROSE_LANGUAGETOOL_URL")   # (tests: a stand-in server)

    def running(self) -> bool:
        return bool(self.url) or (self.proc is not None and self.proc.poll() is None)

    def base(self) -> str:
        return self.url or f"http://127.0.0.1:{self.port}"

    def start(self, progress=None) -> None:
        with self.lock:
            if self.running():
                return
            java, jar = _java(), _server_jar()
            if not (java and jar):
                raise RuntimeError("LanguageTool isn't installed")
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
            cmd = [java, "-Xmx1g", "-cp", jar, "org.languagetool.server.HTTPServer", "--port", str(self.port)]
            if _ngrams():
                cmd += ["--languageModel", _ngrams()]
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=os.path.dirname(jar), **HIDDEN)
            if progress is not None:
                progress.begin("Starting LanguageTool", 0.0, 0.3)
                progress.part(0.0, drift_to=0.95)
            for _ in range(240):
                time.sleep(0.25)
                if self.proc.poll() is not None:
                    raise RuntimeError("LanguageTool stopped as it started")
                try:
                    with urllib.request.urlopen(self.base() + "/v2/languages", timeout=2):
                        return
                except OSError:
                    continue
            self.stop()
            raise RuntimeError("LanguageTool didn't start within a minute")

    def touch(self) -> None:
        with self.lock:
            if self.timer:
                self.timer.cancel()
            self.timer = threading.Timer(IDLE, self.stop)
            self.timer.daemon = True
            self.timer.start()

    def stop(self) -> None:
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            self.proc = None

    def check_text(self, text: str, language: str, disabled_rules: list, disabled_categories: list) -> list:
        """LanguageTool's matches in one text, "picky" (every style rule)."""
        data = {"text": text, "language": language, "level": "picky"}
        if disabled_rules:
            data["disabledRules"] = ",".join(disabled_rules)
        if disabled_categories:
            data["disabledCategories"] = ",".join(disabled_categories)
        req = urllib.request.Request(self.base() + "/v2/check", data=urllib.parse.urlencode(data).encode("utf-8"), method="POST")
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.load(resp).get("matches", [])


SERVER = Server()
atexit.register(SERVER.stop)


def check(texts: list[str], language: str, disabled_rules: list, disabled_categories: list, progress) -> dict:
    """Each paragraph's issues (texts: the paragraphs, each once): [{offset, length, message, rule,
    description, category, categoryName, issueType, replacements}] per text. Paragraphs go together,
    a blank line between, in requests of up to CHUNK characters."""
    SERVER.start(progress)
    results: list[list] = [[] for _ in texts]
    batches, cur, size = [], [], 0
    for i, t in enumerate(texts):
        if cur and size + len(t) > CHUNK:
            batches.append(cur)
            cur, size = [], 0
        cur.append(i)
        size += len(t) + 2
    if cur:
        batches.append(cur)
    for n, batch in enumerate(batches):
        progress.begin(f"Checking ({n + 1} of {len(batches)})", 0.3 + 0.7 * n / len(batches), 0.3 + 0.7 * (n + 1) / len(batches))
        joined, starts, at = "", [], 0
        for i in batch:
            starts.append(at)
            joined += texts[i] + "\n\n"
            at += len(texts[i]) + 2
        for m in SERVER.check_text(joined, language, disabled_rules, disabled_categories):
            off = m.get("offset", 0)
            k = max(j for j in range(len(batch)) if starts[j] <= off)
            i = batch[k]
            local = off - starts[k]
            if local + m.get("length", 0) > len(texts[i]):
                continue   # (across the blank line between two paragraphs)
            rule, cat = m.get("rule") or {}, (m.get("rule") or {}).get("category") or {}
            results[i].append({"offset": local, "length": m.get("length", 0), "message": m.get("message", ""),
                               "rule": rule.get("id", ""), "description": rule.get("description", ""),
                               "category": cat.get("id", ""), "categoryName": cat.get("name", ""),
                               "issueType": rule.get("issueType", ""),
                               "replacements": [r.get("value", "") for r in (m.get("replacements") or [])[:6]]})
        progress.check()
    SERVER.touch()
    return {"results": results, "ngrams": bool(_ngrams())}
