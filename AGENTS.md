# AGENTS.md

Personal Python script pipeline, not a library/package: scraped YouTube title → MusicBrainz discography → `ytmusicapi` song search → `yt-dlp` MP3 downloads. No tests, linter, CI, or dependency manifest.

## Run / verify

- Run as `python src/main.py` **from the repo root**, not `python -m src.main`: there is no package/`__init__.py`, and modules use flat imports (`from music import *`) that rely on `src/` being the script dir on `sys.path`.
- **Python ≥ 3.12 required.** `src/music.py` uses PEP 701 nested same-quote f-strings (lines 75, 144) that are `SyntaxError` on 3.10/3.11 (the system `python3` here is 3.10). Not fixable by flags — raise the interpreter or rewrite those strings.
- Undeclared deps: `selenium`, `musicbrainzngs`, `ytmusicapi`, `yt-dlp`, `pytube` (imported but unused), plus **FFmpeg on PATH** (yt-dlp MP3 postprocessor). No `requirements.txt` — install manually.
- No end-to-end run is possible on Linux as-is: `src/webscraping.py:8` hardcodes `D:\Projects\Gitea\LinkThatArtist\driver\msedgedriver.exe` and launches Selenium **at import time** (Edge only, despite bundled `geckodriver.exe`). Fix the path/OS before testing.

## Current behavior / gotchas

- Input URL is hardcoded at `src/main.py:6`; `main()` runs on import (line 32), no `__main__` guard, no CLI. Change line 6 to test another artist.
- `getArtistName()` returns the full video title (e.g. `"Eminem - Lose Yourself [HD]"`), not the artist; everything downstream matches by substring (`artist["name"] in title`, `track in title`).
- Discography is effectively a single release group: `limit = 1` and the pagination loop is commented out (`src/music.py:29-48`). Re-enable to fetch full catalogs.
- `album = {}` is created outside the loop (`src/music.py:51`) and appended each iteration, so every entry in `albums` aliases the same dict. Create it inside the loop when fixing.
- If no MusicBrainz artist matches, `artist_id`/`artist_name` are unbound → `UnboundLocalError` (`src/music.py:112`).
- Track filtering: drop recordings < 60 s (`MIN_DURATION = 60000` ms) and titles containing `SKIP_KEYWORDS` (interlude, skit, intro, outro, remix, album, remastered) — `src/music.py:13-14`.
- Downloads go to `downloads/<Artist>/<Album>/<Track>.mp3`; 5-thread pool, skips existing `.mp3`, 3 blind attempts with no per-attempt logging — only the final failure prints (`src/music.py:175-191`).
- `downloads/` and `.env` are gitignored. `downloads/` contains the user's real MP3s — don't delete it. `.env` holds `USERNAME`/`PASSWORD` that no code reads.
- README overpromises: it claims artist-name input and “generates a list of links”, but the code only takes a URL and downloads audio. Trust the code.
- Committed `driver/*.exe` are Windows binaries; `src/__pycache__` includes stale `.pyc` for modules that no longer exist (`artist`, `selenium`).
- No `.gitattributes`; a clean checkout shows every file as modified due to CRLF/LF churn. Check with `git diff --ignore-all-space` before assuming code changed.

## Conventions

- Match the existing plain-script style: flat `from x import *` imports, module-level globals (e.g. `driver`, `ytmusic`), no classes, no type hints, `print` as the only logging.
- When changing behavior, also update the README's claims and this file's gotchas if they stop being true.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships. Only graphify-out/graph.json is tracked; the rest of graphify-out/ is gitignored.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
