"""Астролябия (ResearchOS 2) — readers (read-only) + safe-write layer.

Readers parse canonical files and return gracefully-empty on any failure.
Writers touch EXACTLY the whitelisted files, atomically, with an anchor
check first and an auto-commit after. stdlib only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import threading
from datetime import date, datetime
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
ROOT = Path(CONFIG["researchos_root"])
sys.path.insert(0, str(ROOT / ".claude" / "scripts"))

WHITELIST = {
    "inbox": ROOT / "ideas" / "inbox.md",
    "predictions": ROOT / "predictions.md",
    "deadlines": ROOT / "calendar" / "deadlines.md",
    "constellations": ROOT / "constellations.json",
}
_LOCK = threading.Lock()


# ---------------- readers ----------------

def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def read_items():
    def go():
        import importlib
        _dc = importlib.import_module("_dashboard_common")
        items, _todos = _dc.collect_items(ROOT)
        live = [i for i in items if i.fields.get("dashboard_state", "").strip().lower()
                in ("active", "waiting-agent", "waiting-human")]
        live.sort(key=lambda i: i.fields.get("dashboard_priority", "P9"))
        return [{
            "label": i.fields.get("dashboard_label", i.id),
            "state": i.fields.get("dashboard_state", ""),
            "prio": i.fields.get("dashboard_priority", ""),
            "next": i.fields.get("dashboard_next", ""),
        } for i in live]
    return _safe(go, [])


def read_deadlines():
    def go():
        t = WHITELIST["deadlines"].read_text(encoding="utf-8")
        up = re.search(r"## Upcoming\n(.*?)(\n## |\Z)", t, re.S)
        return [l[2:].strip() for l in up.group(1).splitlines()
                if l.startswith("- ")] if up else []
    return _safe(go, [])


def read_wagers():
    def go():
        rows = [l for l in WHITELIST["predictions"].read_text(encoding="utf-8").splitlines()
                if l.startswith("| 20")]
        out = []
        for n, r in enumerate(rows):
            c = [x.strip() for x in r.strip("|").split("|")]
            if len(c) >= 5:
                out.append({"i": n, "date": c[0], "wager": c[1], "conf": c[2],
                            "actual": c[3], "delta": c[4],
                            "pending": "pending" in c[3].lower()})
        return out
    return _safe(go, [])


def read_inbox():
    def go():
        out = []
        for l in WHITELIST["inbox"].read_text(encoding="utf-8").splitlines():
            m = re.match(r"^- \[( |x)\] (.*)", l)
            if m:
                out.append({"i": len(out), "done": m.group(1) == "x", "text": m.group(2)})
        return out
    return _safe(go, [])


def read_index_sections():
    def go():
        idx = (ROOT / "INDEX.md").read_text(encoding="utf-8")
        def sec(h):
            m = re.search(rf"## {h}\n(.*?)(\n## |\Z)", idx, re.S)
            if not m:
                return []
            return [re.sub(r"^(\d+\. |- )", "", l).strip()
                    for l in m.group(1).splitlines()
                    if re.match(r"^(\d+\. |- )", l)]
        return {"bottlenecks": sec("Current Bottlenecks"),
                "flagged": sec(r"Flagged for user \(decisions/confirmations only you can make\)")}
    return _safe(go, {"bottlenecks": [], "flagged": []})


def read_constellations():
    def go():
        return json.loads(WHITELIST["constellations"].read_text(encoding="utf-8"))
    return _safe(go, {"projects": []})


def state():
    return {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "items": read_items(),
        "deadlines": read_deadlines(),
        "wagers": read_wagers(),
        "inbox": read_inbox(),
        "index": read_index_sections(),
        "constellations": read_constellations(),
    }


def summary():
    it = read_items()
    dl = read_deadlines()
    return {
        "next_action": it[0]["label"] if it else "—",
        "next_deadline": dl[0][:80] if dl else "—",
        "inbox_open": sum(1 for x in read_inbox() if not x["done"]),
        "wagers_pending": sum(1 for w in read_wagers() if w["pending"]),
    }


# ---------------- safe-write layer ----------------

class WriteError(Exception):
    def __init__(self, code, msg):
        self.code, self.msg = code, msg


def _atomic_write(path: Path, text: str):
    fd = tempfile.NamedTemporaryFile("w", dir=str(path.parent), delete=False,
                                     encoding="utf-8", newline="")
    try:
        fd.write(text)
        fd.close()
        Path(fd.name).replace(path)
    finally:
        try:
            Path(fd.name).unlink(missing_ok=True)
        except Exception:
            pass


def _commit(key: str, verb: str):
    path = WHITELIST[key]
    rel = str(path.relative_to(ROOT)) if str(path).startswith(str(ROOT)) else str(path)
    subprocess.run(["git", "-C", str(ROOT), "add", "--", rel],
                   capture_output=True, timeout=15)
    subprocess.run(["git", "-C", str(ROOT), "commit", "--only", "-m",
                    f"astrolabe: {verb}", "--", rel],
                   capture_output=True, timeout=15)


def _rebuild_mirrors():
    for s in ("build-vscode-dashboard.py", "build-html-dashboard.py", "build-cockpit.py"):
        args = [sys.executable, str(ROOT / ".claude" / "scripts" / s)]
        if "html-dashboard" in s:
            args += ["--no-drift", "--quiet"]
        try:
            subprocess.Popen(args, cwd=str(ROOT),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass


def _edit(key: str, anchor: str, transform, verb: str):
    """Generic guarded edit: anchor check -> transform(text) -> atomic -> commit."""
    with _LOCK:
        path = WHITELIST[key]
        if not path.exists():
            raise WriteError(409, f"{path.name} missing")
        text = path.read_text(encoding="utf-8")
        if anchor and anchor not in text:
            raise WriteError(409, f"anchor '{anchor}' not found in {path.name}")
        new = transform(text)
        if new == text:
            raise WriteError(409, "edit produced no change")
        _atomic_write(path, new)
        _commit(key, verb)
    _rebuild_mirrors()


def add_inbox(text: str):
    text = (text or "").strip()
    if not text:
        raise WriteError(400, "empty text")
    if "\n" in text:
        raise WriteError(400, "single line only")
    line = f"- [ ] {date.today().isoformat()} — {text}"
    _edit("inbox", "Capture protocol",
          lambda t: t.rstrip("\n") + "\n" + line + "\n",
          "capture to inbox")
    return line


def toggle_inbox(index: int):
    def transform(t):
        lines = t.splitlines()
        n = -1
        for j, l in enumerate(lines):
            if re.match(r"^- \[( |x)\] ", l):
                n += 1
                if n == index:
                    lines[j] = (l.replace("- [ ]", "- [x]", 1) if "- [ ]" in l
                                else l.replace("- [x]", "- [ ]", 1))
                    return "\n".join(lines) + "\n"
        raise WriteError(404, f"inbox item {index} not found")
    _edit("inbox", "Capture protocol", transform, f"toggle inbox #{index}")


def add_wager(wager: str, conf: str):
    wager = (wager or "").strip().replace("|", "/")
    conf = (conf or "").strip()
    if not wager or not re.match(r"^0?\.\d\d?$|^1(\.0+)?$", conf):
        raise WriteError(400, "need wager text and conf in (0,1]")
    row = f"| {date.today().isoformat()} | {wager} | {conf} | pending | |"
    _edit("predictions", "| date |",
          lambda t: t.rstrip("\n") + "\n" + row + "\n",
          "add wager")


def resolve_wager(index: int, actual: str, delta: str):
    actual = (actual or "").strip().replace("|", "/") or "—"
    delta = (delta or "").strip().replace("|", "/")
    def transform(t):
        lines = t.splitlines()
        n = -1
        for j, l in enumerate(lines):
            if l.startswith("| 20"):
                n += 1
                if n == index:
                    c = [x.strip() for x in l.strip("|").split("|")]
                    if len(c) < 5:
                        raise WriteError(409, "malformed row")
                    c[3], c[4] = actual, delta
                    lines[j] = "| " + " | ".join(c) + " |"
                    return "\n".join(lines) + "\n"
        raise WriteError(404, f"wager row {index} not found")
    _edit("predictions", "| date |", transform, f"resolve wager #{index}")


def add_deadline(text: str, when: str = ""):
    text = (text or "").strip().replace("\n", " ")
    if not text:
        raise WriteError(400, "empty text")
    when = (when or "").strip()
    if when and not re.match(r"^20\d\d-\d\d-\d\d$", when):
        raise WriteError(400, "date must be YYYY-MM-DD")
    line = f"- {when} — {text}" if when else f"- (no date) — {text}"
    _edit("deadlines", "## Upcoming",
          lambda t: t.replace("## Upcoming\n", "## Upcoming\n\n" + line + "\n", 1),
          "add deadline")


def toggle_star(project: str, star_index: int, done: bool):
    def transform(t):
        data = json.loads(t)
        for p in data.get("projects", []):
            if p.get("id") == project:
                p["stars"][star_index]["done"] = bool(done)
                if done:
                    p["stars"][star_index]["date"] = date.today().isoformat()
                return json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        raise WriteError(404, f"project {project} not found")
    _edit("constellations", '"projects"', transform, f"star {project}[{star_index}]={done}")
