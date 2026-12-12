# AGENTS.md

Personal Python script pipeline, not a library/package: YouTube URL or artist name → MusicBrainz discography → `ytmusicapi` song search → `yt-dlp` MP3 downloads. No linter or CI.

## Run / verify

- Run as `python src/main.py` **from the repo root**, not `python -m src.main`: there is no package/`__init__.py`, and modules use flat imports (`from music import *`) that rely on `src/` being the script dir on `sys.path`.
- Python ≥ 3.10. Install deps with `pip install -r requirements.txt`; **FFmpeg must be on PATH** (yt-dlp MP3 postprocessor).
- `python src/main.py` uses the `DEFAULT_URL` constant in `src/main.py`; pass a URL positionally, or `--artist "Name"` to skip YouTube entirely. `--list` prints links without downloading; `-o DIR` changes the output root.
- `python src/stringEdit.py` runs the only self-check (filename/normalization asserts).
- No end-to-end run is possible in this environment: dependencies are not installed and there is no FFmpeg.

## Current behavior / gotchas

- `get_video_title()` in `src/webscraping.py` reads yt-dlp metadata (no Selenium/browser). The committed `driver/*.exe` files are unused and can be deleted.
- `Discography()` searches MusicBrainz by the full video title (e.g. `"Eminem - Lose Yourself [HD]"`) and matches artist names by case-insensitive substring. `--artist` passes the name straight through.
- Pagination is enabled (`limit = 100`): the full release-group catalog is fetched. `Album` release groups (no secondary type) are downloaded by album; `Single` release groups go into a `Singles` folder, skipping tracks already on an album by recording ID or version-stripped normalized title (`base_title`). EPs are skipped. Large catalogs mean many MusicBrainz + ytmusic requests and can take a long time; MusicBrainz is throttled to ~1 request/second.
- If no MusicBrainz artist matches, `Discography()` raises `LookupError`; `main()` turns that into a clean exit.
- Track filtering: drop recordings < 60 s (`MIN_DURATION = 60000` ms) and titles containing `SKIP_KEYWORDS` (interlude, skit, intro, outro, remix, album, remastered) — `src/music.py`.
- `search_song()` only accepts `song`/`video` results with a `videoId`; unmatched tracks are printed and skipped.
- Downloads go to `<output>/<Artist>/<Album>/<Track>.mp3` at 320 kbps (`Singles` is used as the album for non-album singles); 5-thread pool, skips existing `.mp3`, 3 attempts with a short backoff, and the final failure prints. Source audio is already lossy, so 320 kbps MP3 is the best MP3 output, not lossless.
- `downloads/` and `.env` are gitignored. `downloads/` contains the user's real MP3s — don't delete it. `.env` holds `USERNAME`/`PASSWORD` that no code reads.
- `src/__pycache__` includes stale `.pyc` for modules that no longer exist (`artist`, `selenium`).

## Conventions

- `.gitattributes` normalizes all text files to LF; don't hand-convert line endings.
- Match the existing plain-script style: flat `from x import *` imports, module-level globals (e.g. `ytmusic`), no classes, no type hints, `print` as the only logging.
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
