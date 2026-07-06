# SPEC: «Астролябия» · ResearchOS 2 — interactive life+research cockpit

> **Status 2026-07-06:** Phase 1 SHIPPED (this repo; originally built inside
> ResearchOS, moved out same day). Daemon live on 127.0.0.1:4816, gates G1–G4
> passed (localhost binding; graceful degradation with predictions.md absent;
> verbatim inbox round-trip + auto-commit; wager resolve = single-line diff;
> path-traversal/malformed-input fuzz rejected). **Deviation from the original
> brief, now canonical: stdlib http.server instead of FastAPI/uvicorn — zero
> dependencies, no venv; §1's uv/venv instructions are OBSOLETE for the server
> itself.** Executor for Phases 2–3: work IN THIS REPO, read CLAUDE.md first.
> App code lives here; the four writable files + constellations.json live in
> ResearchOS (config.json → researchos_root).

**Date issued:** 2026-07-06 · **Issued by:** Fable 5 session (12-question user interview)
**Executor:** Claude Opus 4.8, interactive session, this Mac (macOS arm64, Darwin 23.3)
**Working repo for app code:** `~/Documents/My Code/astrolabe` (this repo)
(quote ALL paths — spaces + Cyrillic everywhere; `git -C "<path>"`).

## Product definition (locked by user interview 2026-07-06 — do not re-litigate)

A **fully-interactive, Russian-language, dark-cosmos, private** cockpit for the
user's research + life state. Menu-bar presence, localhost web app, safe writes
only. Three modes matching the user's real moments: **Утро** (orientation),
**Вечер** (review/wrapup), **Неделя** (planning). Motto and design language:
**per aspera ad astra** — progress is rendered as constellations, open gaps are
the тернии along the star-path.

Locked decisions: Mac-only · read+write app (write scope strictly limited, §4)
· graph is background decoration with full orbit2 one click away · dark cosmos
aesthetic (reuse the existing idiom) · menu-bar entry via SwiftBar · RU UI
labels (content verbatim as-is) · includes read-only health/training tiles from
the Obsidian vault · single user, no auth, **bind 127.0.0.1 only**.

Anti-goal (the `app/` graveyard lesson, May 2026): the app is a **veneer over
canonical files**, never a second source of truth. If the daemon dies, nothing
is lost and every existing workflow (terminal, cockpit.html, hooks) still works.

## Machine constraints (violating any = task failure)

1. **Never install into anaconda base python** (numpy-1.26.4-pinned). The app
   gets its own venv via `uv` (see layout).
2. **No sudo, no system-wide changes.** User scope only (`~/Library/LaunchAgents`).
3. **Yandex.Disk repos**: code lives in the ResearchOS repo (synced) but the
   **venv, logs, and runtime state live OUTSIDE sync** at `~/.local/astrolabe/`
   (sync churn on venvs is unacceptable). Never delete/overwrite user files.
4. **No external network calls anywhere in the app** (health + research data):
   no CDNs, no fonts, no telemetry; vendor everything inline. Runtime must be
   verifiable localhost-only (gate G7).
5. Do not modify existing ResearchOS hooks/scripts except where §6 explicitly
   says; back up any `~/Library/LaunchAgents` or SwiftBar files you replace.
6. Obsidian vault (`/Users/artursidorenko/Obsidian/LLM Space`) is **read-only**
   for this app, forever. Health data never leaves localhost.
7. If a step needs a user account, a paid thing, or an ambiguous scope call:
   STOP that item, mark BLOCKED in the report, continue with the rest.

## 1. Layout

```
~/Documents/My Code/astrolabe/   # THIS repo (commit per phase)
  server.py                      # FastAPI app (uvicorn), all endpoints
  readers.py                     # canonical-file parsers (see §3)
  writers.py                     # safe-write layer (see §4)
  (constellations.json moved to ResearchOS root — state, not code)
  config.json                    # repo list, vault path, port (default 4816)
  static/                        # ONE html shell + css + js, all local
  README.md                      # run/uninstall/rollback instructions
~/.local/astrolabe/              # NOT synced: .venv/ (uv), logs/, state.json
~/Library/LaunchAgents/com.sidorenko.astrolabe.plist
SwiftBar plugin: astrolabe.1m.sh (location per SwiftBar config, §6)
```

Setup: `uv venv ~/.local/astrolabe/.venv && uv pip install --python ~/.local/astrolabe/.venv fastapi uvicorn` (pin versions in README). Python entry
always via that venv's interpreter; **never** plain `python3`.

## 2. Views (RU labels; dark cosmos = reuse `ResearchOS/cockpit.html`'s palette
`#04050c` bg, `#7fa8ff/#d9b44a/#c77fff/#4dd0c4/#ff8f7f/#8fd07f` accents, Avenir,
letter-spaced uppercase card titles, drifting-starfield canvas backdrop — read
that file and `graphify-out/orbit.html` in the Convergence repo for the idiom)

**Утро** (default 05:00–12:00): огромное поле «inbox: …» сверху (Enter →
POST /api/inbox, поле очищается, звёздочка-подтверждение); ГЛАВНОЕ СЕЙЧАС
(live dashboard items, top 3); ДЕДЛАЙНЫ (upcoming, gold); СОЗВЕЗДИЕ ДНЯ (the
constellation strip of the project owning the top action).

**Вечер** (17:00–24:00): ЧТО СДВИНУЛОСЬ СЕГОДНЯ — for each repo in
config.json's `repos` list run `git -C <repo> log --since=05:00 --oneline`
(subprocess, timeout 5s each, skip missing/unmounted gracefully); СТАВКИ —
pending wagers with «Разрешить» buttons (resolve dialog → POST); ИНБОКС —
today's captures with checkboxes (toggle → POST); НЕ ЗАКОММИЧЕНО — repos with
dirty counts (`git status --porcelain | wc -l`), as a wrapup nudge.

**Неделя**: УЗКИЕ МЕСТА + РЕШЕНИЯ ЗА ТОБОЙ (INDEX.md sections); ЗДОРОВЬЕ
СОСТОЯНИЕ ПРОЕКТОВ — health board: one card per active project (last commit
date, dirty count, open-gap count where a ResearchOS paper folder maps, next
action); ПАНОРАМА СОЗВЕЗДИЙ (all star-paths, §5); ЛАНДШАФТ counts; кнопка
«ОРБИТАЛЬНАЯ КАРТА» → serve the Convergence repo's `graphify-out/orbit2.html`
via `GET /orbit` (read file, serve bytes — do not copy it).

Mode auto-selects by local time; manual tabs always visible. Plus a thin
ЖИЗНЬ row on Утро+Неделя: 2–3 read-only tiles from the vault's `Health/`
(inspect its locked Dataview/frontmatter schema FIRST; render whatever trend
is cheaply available — e.g. last training entry date + this-week count; if
the schema resists a 30-minute read, ship one «последняя запись: <дата>»
tile and note it in the report — do NOT invent metrics).

## 3. Readers (all read-only, parse-don't-guess)

- Dashboard items: import `_dashboard_common.collect_items(ROOT)` from
  `ResearchOS/.claude/scripts` (returns `(items, todos)`; item fields dict has
  `dashboard_label/state/priority/next/updated`). Reuse, don't reimplement.
- `calendar/deadlines.md`: `## Upcoming` bullets; date-prefixed lines sort first.
- `predictions.md`: table rows `| date | wager | conf | actual | delta |`;
  "pending" = actual column contains "pending".
- `ideas/inbox.md`: `- [ ]` / `- [x]` lines after the protocol header.
- `INDEX.md`: `## Current Bottlenecks` (numbered) and `## Flagged for user …`
  (bulleted) — regex like `build-cockpit.py` does (read it).
- `LANDSCAPE.md`: counts per section (again see build-cockpit.py).
- git info: subprocess with explicit `-C`, `--no-pager`, timeouts; never `cd`.
- Every reader returns gracefully-empty on missing file (the app must render
  with ANY subset of sources absent — gate G2).

## 4. Safe-write layer — the heart of the contract

Writable files: **exactly four**, all in ResearchOS: `ideas/inbox.md`,
`predictions.md`, `calendar/deadlines.md`, `astrolabe/constellations.json`.
Everything else is read-only; the API must be structurally incapable of
writing elsewhere (whitelist dict path-resolved with `.resolve()`; reject
anything not identical to a whitelist entry — no user-supplied paths, ever).

Endpoints (JSON; 4816; errors as `{error}` with 4xx):
- `POST /api/inbox {text}` → append `- [ ] 2026-MM-DD — <text verbatim>` to the
  end of inbox.md. No rephrasing, no truncation.
- `POST /api/inbox/toggle {index}` → flip `[ ]`↔`[x]` of the i-th checkbox line.
- `POST /api/wager {wager, conf}` → append table row with today's date,
  actual=`pending`, delta=``.
- `POST /api/wager/resolve {row_index, actual, delta}` → edit ONLY that row's
  last two cells.
- `POST /api/deadline {date?, text}` → append to `## Upcoming`;
  `POST /api/deadline/done {index}` → move the line to `## Done`.
- `POST /api/constellation/star {project, star_index, done}` → toggle a star.
- `GET /api/summary` → tiny JSON for SwiftBar: next action, next deadline,
  inbox count, pending wagers.

Write protocol per request (writers.py, one code path for all):
1. read file, verify expected structural anchor exists (e.g. `## Upcoming`);
   mismatch → 409, no write;
2. apply the minimal edit in memory; assert the diff touches only intended
   line(s);
3. write atomically (tmp + rename);
4. `git -C ResearchOS add <file> && git commit -m "astrolabe: <verb> <file>"`
   — auto-commit every write; if the repo has staged foreign changes, commit
   ONLY the target file (`git commit -- <file>`… use `git add <file>` +
   `git commit -m … -- <file>`);
5. fire-and-forget rebuild of mirrors: run the three existing build scripts
   (`build-vscode-dashboard.py`, `build-html-dashboard.py --no-drift --quiet`,
   `build-cockpit.py`) with the repo's own python3, non-blocking.

Concurrency: a single `threading.Lock` around the whole write path (one user).

## 5. Constellations (per aspera ad astra)

`astrolabe/constellations.json` — hand/agent-editable contract:
```json
{"projects": [{"id": "convergence-rates", "name_ru": "Сходимость CTRW",
  "star_final": "resubmit", "stars": [
    {"label": "ревизия раунд 1", "done": true, "date": "2026-05-26"},
    {"label": "GAP-A5–A9 закрыты", "done": true, "date": "2026-07-06"},
    {"label": "секция численных экспериментов", "done": false},
    {"label": "merge-vs-companion решение", "done": false},
    {"label": "resubmit ✦", "done": false}],
  "terniya": ["GAP-A10"]}, …]}
```
Seed it from current truth for: convergence-rates (above), mayer-tc1
(ответы рефери ✓ → адверсарная проверка ☐ → resubmit ✦), improved-rates
(χ\*\* Rung 1+2 verified ✓ → Rung 3 ☐ → merge/companion ✦), proceedings
(ToC v3.4 ✓ → Phase 0 главы ☐ → рукопись в МЦНМО ✦), dissertation
(глава-статус — read diss context from ResearchOS INDEX only; if unclear,
2 generic stars + note). Renderer (canvas, in the cosmos backdrop): each
project = a gently-curved polyline of 4–7 stars across its strip; done =
lit (glow, `#e8eeff`), pending = dim outline, the NEXT pending star pulses;
final star is larger with the project's accent color; тернии = small red-ish
`✕` marks between the current and next star; hover → label tooltip. Must
read beautifully at a glance and degrade to a simple list if canvas fails.

## 6. Menu bar + daemon

- **SwiftBar**: check if installed (`ls /Applications/SwiftBar.app` or brew).
  If absent: `brew install --cask swiftbar` (user-scope cask; if brew is
  broken/asks for sudo → BLOCKED, ship the plugin file + instructions
  instead). Plugin `astrolabe.1m.sh`: curl `/api/summary` (0.5s timeout);
  menu bar shows `✦ <next action, 28 chars>`; dropdown: Утро/Вечер/Неделя
  (open `http://127.0.0.1:4816/#<view>`), «Захватить в инбокс…» (osascript
  `display dialog` → POST /api/inbox), «Демон: перезапустить» (launchctl
  kickstart). Daemon down → show `✦ офлайн` + start item, never error text.
- **launchd**: `com.sidorenko.astrolabe.plist` — RunAtLoad, KeepAlive,
  `ProgramArguments = [~/.local/astrolabe/.venv/bin/python, -m, uvicorn, …,
  --host, 127.0.0.1, --port, 4816]`, WorkingDirectory = ResearchOS/astrolabe,
  logs → `~/.local/astrolabe/logs/{out,err}.log`. Load with
  `launchctl bootstrap gui/$(id -u) <plist>`.
- Do NOT wire the daemon into ResearchOS git hooks. One optional line in
  `session-heartbeat.sh` (allowed edit): print the app URL if the port
  answers.

## 7. Phases & gates (commit per phase in ResearchOS; paste evidence per gate)

**Phase 1 — daemon + readers + Утро + safe writes (inbox/wager).**
G1: `curl 127.0.0.1:4816/api/summary` returns real data; `lsof -iTCP:4816`
shows 127.0.0.1 binding only.
G2: rename `predictions.md` → app still renders every view (then restore) —
graceful degradation proven.
G3: POST /api/inbox round-trip: verbatim line in file + auto-commit in
`git log -1`; wager resolve → `git diff HEAD~1` touches exactly one line.
G4: write-scope fuzz: POST with path-traversal payloads and to a
non-whitelisted filename → 4xx, zero writes (`git status` clean).

**Phase 2 — Вечер + Неделя + health tiles + orbit serving.**
G5: all three views render in RU; headless screenshots of each saved next to
the report; «что сдвинулось» shows today's real commits from ≥2 repos.
G6: vault read-only proof: record `find "…/LLM Space" -newer <stamp>` before/
after a full manual pass — empty.
G7: no-network: `grep -RInE "https?://" astrolabe/static astrolabe/*.py`
has no executable external refs; with the app open, `lsof -p <pid> -i` shows
localhost only.

**Phase 3 — constellations + SwiftBar + launchd.**
G8: toggle a star via API → json changed (single-key diff), commit made,
re-render shows it lit.
G9: `launchctl kickstart -k` restarts it; after `launchctl bootout` +
re-bootstrap it serves again (reboot-survival proxy).
G10: **kill-the-daemon gate**: `kill -9` the process → cockpit.html, hooks,
terminal workflow all unaffected (run heartbeat script, confirm normal);
canonical files untouched.
G11: SwiftBar shows the live next action; the capture dialog appends to inbox.
G12: server render of any view < 200 ms (time curl), page interactive < 1 s.

## 8. Wager discipline (eat the dogfood)

Before Phase 1, append your own row to `predictions.md`: which gates you
expect to fail on first attempt + confidence. Resolve it honestly at the end.

## 9. Report

`REPORT.md` (this repo): gates
table with pasted evidence; screenshots list; every file created/modified
(incl. plist + SwiftBar paths and their backups); deviations + BLOCKED items;
uninstall procedure verified as text (bootout, rm plist, rm ~/.local/astrolabe,
`git -C ResearchOS revert` span); one honest paragraph "what rots first".

## Definition of done

- [ ] All 12 gates pass or are honestly BLOCKED with evidence
- [ ] Anaconda untouched (`python3 -c "import numpy; print(numpy.__version__)"` → 1.26.4)
- [ ] All app writes confined to the four whitelisted files (git log proves it)
- [ ] Vault mtimes unchanged; no external network anywhere
- [ ] Three phase commits in ResearchOS + report written
