# Астролябия · ResearchOS 2 — agent guide

Interactive local cockpit (daemon on `127.0.0.1:4816`) over the user's
ResearchOS meta-layer at
`/Users/artursidorenko/Yandex.Disk-a.sidorenko1998.localized/ResearchOS`
(path in `config.json → researchos_root`; quote all paths — spaces/Cyrillic).
Product decisions were locked by a 12-question user interview (2026-07-06) and
live in `SPEC.md` — do not re-litigate them.

## Hard rules (violating any = failure)

1. **Write whitelist is sacred.** The app writes EXACTLY four files, all inside
   ResearchOS: `ideas/inbox.md`, `predictions.md`, `calendar/deadlines.md`,
   `constellations.json`. Every write: anchor check → atomic tmp+rename →
   `git commit --only` with `astrolabe:` prefix. Never widen this list; never
   accept user-supplied paths.
2. **Kill-the-daemon must always be safe.** Canonical files are the only truth;
   the app is a veneer. Any feature that would make the daemon stateful-critical
   is out of scope by definition.
3. **stdlib only.** No pip installs, no venvs, no node. (The anaconda base
   python is numpy-pinned and shared with the user's numerics — never install
   into it.) `python3 server.py` must be the whole story.
4. **No network beyond 127.0.0.1.** No CDNs, fonts, telemetry; health data and
   research state never leave the machine.
5. **Obsidian vault** (`config.json → vault`) is read-only, forever.
6. UI language: Russian labels, content verbatim. Aesthetic: the dark-cosmos
   idiom (see `static/app.html` and ResearchOS `cockpit.html`).
7. Run/verify: start daemon, `curl 127.0.0.1:4816/api/summary`; the smoke test
   for any change is the relevant gate in `SPEC.md` §Gates.

## Layout

`server.py` (stdlib HTTP, routes) · `lib.py` (readers + safe-write layer) ·
`static/app.html` (single-file UI) · `config.json` (port, researchos_root,
repos list, vault, orbit_html) · `SPEC.md` (product spec + phases + gates) ·
runtime state/logs OUTSIDE this repo and outside Yandex at `~/.local/astrolabe/`.

Global conventions (~/.claude/CLAUDE.md) apply: never invent identifiers,
announce before committing, file-safety on Yandex-synced paths.
