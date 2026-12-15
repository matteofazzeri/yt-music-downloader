# AGENTS.md

Personal Python music pipeline: YouTube URL or artist name → MusicBrainz discography → `ytmusicapi` song search → `yt-dlp` MP3 downloads, plus a FastAPI REST backend and a Vue 3 + Vite + Tailwind SPA in `frontend/`. No linter or CI.

## UI/UX

- Prima di modifiche UI, leggi `PRODUCT.md` e `DESIGN.md`.
- Usa Impeccable (`/impeccable critique`, `/impeccable polish`, `/impeccable audit`) per rifiniture e audit.
- Rispetta i token in `frontend/src/style.css` e le regole di `DESIGN.md` (in particolare The One Signal Rule, The Tonal Stack Rule, The Lift-Only Rule).
- Non introdurre colori hardcoded né un secondo accento.
- Per contrasto/accessibilità, se disponibili, usa `sprezzature-accessibility` e `sprezzature-colors`.

## Test e smoke test

- Ogni istanza headless di Edge/Chrome per smoke test DEVE essere lanciata con `--mute-audio` (e, se serve, `--autoplay-policy=document-user-activation-required`), così i test del player non emettono audio reale dalle casse.
- Preferire `http://127.0.0.1:5174/?test=1` come URL di test; in `Player.vue` la presenza di `?test=1` (o `window.__LTA_TEST__ === true`) forza `audio.muted = true` prima di ogni `play()`.

## Run / verify

- Run from the repo root as `python api/main.py` / `python api/server.py`, not `python -m api.main`: there is no package/`__init__.py`, and modules use flat imports (`from music import *`) that rely on `api/` being on `sys.path`.
- Python ≥ 3.10. Install deps with `pip install -r api/requirements.txt`. FFmpeg comes from `imageio-ffmpeg` (`FFMPEG_LOCATION` in `api/music.py`); no system FFmpeg is required. The frontend needs Node.js `^20.19.0 || >=22.12.0`.
- `api/config.py` loads `api/config.toml` (or `LTA_CONFIG`) with `tomllib`/`tomli`, then applies env overrides; entry points apply CLI flags last. Relative paths resolve from the repo root. Precedence: CLI > env > file > default.
- `python api/main.py` uses the `DEFAULT_URL` constant in `api/main.py`; pass a URL positionally, or `--artist "Name"` to skip YouTube. `--list` prints links without downloading; `-o DIR` overrides the configured staging directory.
- `python api/server.py` starts the FastAPI backend on [http://127.0.0.1:8000](http://127.0.0.1:8000) (interactive docs at `/docs`). `-o DIR` overrides the staging directory, `--host`/`--port` change binding, `--reload` enables auto-reload. Defaults: `downloads/` and `library.db` at the repo root when unpackaged, `~/Music/LinkThatArtist` as staging when packaged.
- Equivalent direct uvicorn start from the repo root: `uvicorn server:app --app-dir api --host 127.0.0.1 --port 8000` (add `--reload` in development). Use one worker: jobs live in process memory.
- Smoke test: `curl http://127.0.0.1:8000/api/library` and `curl http://127.0.0.1:8000/api/jobs`.
- Frontend: `cd frontend && npm install` once, then `npm run dev` on port 5173. Run it alongside `python api/server.py` in a second terminal; open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` to `http://127.0.0.1:8000`. `npm run build` writes `frontend/dist`; `npm run preview` serves it on port 4173.
- Self-checks: `python api/config.py` (resolved paths), `python api/stringEdit.py` (filename/normalization), `python api/tagging.py` (ID3 tag writing on a temporary file), and `python api/database.py` (SQLite cache round-trip on a temporary DB). Frontend queue logic: `npm test` in `frontend/` (Node built-in test runner).
- Packaging is not set up for the API + frontend split; run the backend and frontend separately with the commands above.

## Current behavior / gotchas

- `get_video_title()` in `api/webscraping.py` reads yt-dlp metadata (no Selenium/browser).
- `Discography()` and `preview_artist()` share `_artist_release_groups()`: MusicBrainz search by the full video title (e.g. `"Eminem - Lose Yourself [HD]"`), matching artist names by case-insensitive substring. `--artist` passes the name straight through.
- Pagination is enabled (`limit = 100`): the full release-group catalog is fetched. `Album` release groups (no secondary type) are downloaded by album; `Single` release groups go into a `Singles` folder, skipping tracks already on an album by recording ID or version-stripped normalized title (`base_title`). EPs are skipped. Large catalogs mean many MusicBrainz + ytmusic requests and can take a long time; MusicBrainz is throttled to ~1 request/second.
- If no MusicBrainz artist matches, `_artist_release_groups()` raises `LookupError`; `main()` and the API download worker turn that into a clean failure, while `POST /api/search` returns 404.
- `preview_artist()` returns `{id, artist, releases: [{id, title, type, year, cover_url, tracks: [{id, title, duration, is_downloaded}]}]}` for Album/Single release groups (no secondary type), reusing the same duration/keyword filters as downloads. `id` is the MusicBrainz artist ID; release and track IDs are MusicBrainz release-group/track IDs. `cover_url` comes from Cover Art Archive `front-500`. `is_downloaded` is `false` on fresh previews and reflects the DB flag on cached searches. It never queries ytmusic or downloads anything; a large catalog can take minutes because MusicBrainz is throttled.
- Track filtering: drop recordings < 60 s (`MIN_DURATION = 60000` ms) and titles containing `SKIP_KEYWORDS` (interlude, skit, intro, outro, remix, album, remastered) — `api/music.py`.
- `search_song()` only accepts `song`/`video` results with a `videoId`; unmatched tracks are printed and skipped.
- Song dicts now carry `album`, `track_number`, `total_tracks`, `disc_number`, `total_discs`, `year`, and `cover_url` from MusicBrainz. `download_audio()` writes them as ID3v2.3 tags with `mutagen` after yt-dlp finishes, and embeds Cover Art Archive `front-500` art when available. Existing untagged MP3s are tagged when a run matches them; files that already have title/artist/album tags are left alone.
- Downloads go to `<output>/<Artist>/<Album>/<Track>.mp3` at 320 kbps (`Singles` is used as the album for non-album singles); 5-thread pool, skips existing `.mp3`, 3 attempts with a short backoff, and the final failure prints. Source audio is already lossy, so 320 kbps MP3 is the best MP3 output, not lossless. After a track is downloaded (or an existing file is tagged/skipped), `download_audio()` marks the matching cached track in SQLite with `is_downloaded = 1` and `file_path`.
- `api/database.py` owns the SQLite cache (default repo-root `library.db`, configurable with `[paths] db_path` or `LTA_DB_PATH`; gitignored; delete it to refresh cached artists). Tables: `artists`, `albums`, `tracks` (plus `position` columns to preserve preview order and `file_path`/`is_downloaded` for download state), and `favorites` (`track_id`, `created_at`; IDs are library paths such as `Adele/25/All I Ask.mp3`). `get_cached_artist()` matches the name case-insensitively and rebuilds the same JSON as `preview_artist()`; `save_artist_to_db()` upserts without clearing download state. Connections use `check_same_thread=False` and writes are guarded by a `threading.Lock`.
- `api/library.py` owns library scanning, APIC cover extraction, path-safety checks, and the thread-safe `JobLog`. `scan_library()` returns raw metadata plus `has_cover`; `api/server.py` adds relative `stream`/`cover` API paths, so the Vue client must prefix them with the API base URL (or use the Vite proxy).
- `api/server.py` is the FastAPI backend (no HTML). Endpoints: `GET /api/library` → `{tracks, count, root}` with each track enriched by `type`, `year`, `cover_url`, and `favorited` from SQLite (case-insensitive artist + album match; the Cover Art Archive URL is derived from the release-group MBID when missing); `GET /api/stream/{path}` → `audio/mpeg` with HTTP Range via `FileResponse`; `GET /api/cover?track=<id>` → image bytes or 404; `GET /api/favorites` → `{favorites, count}` of liked track IDs; `POST` / `DELETE /api/favorites/{track_id:path}` add/remove one (idempotent, path accepts library IDs with slashes); `GET /api/jobs` → `{jobs}` with the latest 20 jobs and their logs; `POST /api/search` with `{target}` → `{id, artist, releases}` from `preview_artist()`, cached in SQLite: first search hits MusicBrainz and saves, repeat searches return the cached JSON instantly (no job queued, 404 if no artist matches); `POST /api/download` with `{mode: "artist"|"url", target}` or `{mode: "selection", tracks: [{title, album, artist}]}` → 202 `{job}` with the new ID and `state: "queued"` (no log in the create response). Selection jobs run `download_selection()` in `api/main.py`: they resolve each title via `search_song()` and download with title/artist/album tags. Errors use FastAPI's `{"detail": ...}` shape (400 for invalid input, 422 for schema errors).
- Job states are `queued`, `running`, `done`, `error`. `BackgroundTasks` enqueues the job into one `queue.Queue`; a single daemon worker thread runs downloads sequentially and captures `print` output into the per-job `JobLog`. Jobs are in memory: run one uvicorn worker, and a restart drops queued/running jobs. The CLI disables uvicorn access logs so `/api/jobs` polling doesn't pollute the captured download log.
- CORS defaults to the Vite dev/preview origins (`localhost`/`127.0.0.1` on 5173 and 4173) from `[server] cors_origins`; override with `LTA_CORS_ORIGINS`. `STAGING_ROOT` is where the download worker writes; `LIBRARY_ROOT` is `[paths] library_dir` when set, otherwise staging, and is what `/api/library`, `/api/stream`, and `/api/cover` use. `LTA_STAGING_DIR` overrides staging; `LTA_DOWNLOAD_ROOT` is its legacy alias.
- `frontend/` is Vue 3 + Vite + Tailwind v4. Tailwind is wired through `@tailwindcss/vite`; the Spotify dark tokens live in `src/style.css` under `@theme` (no `tailwind.config.js`). `App.vue` fetches `/api/library` once, groups tracks by artist/album, owns the `playQueue` + `currentIndex`, and switches `currentView` (`home`/`liked`/`artists`/`album`/`search`). Queue navigation, shuffle/repeat (`off`/`all`/`one`) helpers live in `src/queue.js`; `Player.vue` has shuffle/repeat controls, volume + mute persisted in `localStorage` (`lta.volume`/`lta.muted`), global `Space`/`ArrowLeft`/`ArrowRight` shortcuts (ignored while typing in inputs), dynamic `document.title` (`Title — Artist`, default `LinkThatArtist`), and Media Session metadata/artwork plus play/pause/previous/next handlers. The header search filters artists, album names, and track titles case-insensitively and enters `search` on input; `SearchView.vue` shows the three result groups and uses `cover_url` → embedded `/api/cover` → gradient for album cards. Views: `Library.vue` (flat Home list, reused for Liked Songs via header/actions props), `ArtistsView.vue` (artist cards, then album cards after selecting an artist), `AlbumView.vue` (album header + tracks); `Player.vue` has previous/play/next and auto-advances on `ended`. Vite proxies `/api` to `127.0.0.1:8000`. `FavoriteButton.vue` renders an SVG heart (`aria-pressed`, 40px tap target, green fill when liked) on every Library/AlbumView/SearchView/Liked Songs row and toggles `/api/favorites/{id}` optimistically, reverting on failure. `DownloadForm.vue` previews artists via `/api/search` with a loading state; `PreviewModal.vue` selects whole releases or single tracks and posts `{mode: "selection", tracks}`, receives the local library tracks, and shows a green check (disabling selection) for tracks already present via backend `is_downloaded` or artist/title matching; Library and Album rows do not show downloaded checks (only PreviewModal does). `App.vue` passes `currentTrack` to Library, ArtistsView, SearchView, AlbumView, and DownloadForm (which forwards it to PreviewModal); current rows/cards use `bg-white/5` + a green ♪, and album/artist cards use `ring-1 ring-accent/60` + ♪. `AlbumView.vue` adds a Play/Shuffle header with release type, year, pluralized track count, total duration, and cover art (`cover_url` → embedded `/api/cover` → gradient); card play FABs reveal on hover and keyboard focus. `DownloadForm.vue` polls `/api/jobs` every 2 s and emits `download-completed`, which makes `App.vue` refetch the library. `Player.vue` has a queue toggle beside repeat: `App.vue` owns `queueOpen` and renders `QueuePanel.vue` (a non-modal right drawer above the player). The panel lists `playQueue`, highlights the current index with `bg-white/5` + ♪, jumps on click, removes non-playing tracks, and reorders with ↑/↓ (no drag-and-drop dependency). Esc or × closes it and returns focus to the toggle.
- `downloads/`, `library.db`, `api/config.toml`, and `.env` are gitignored. `downloads/` contains the user's real MP3s — don't delete it. `.env` holds `USERNAME`/`PASSWORD` that no code reads.

## Roadmap

- `PLANNED-UPDATES.md` is the official feature roadmap. Consult it before planning new work, implement one phase at a time, and tick completed items.

## Conventions

- `.gitattributes` normalizes all text files to LF; don't hand-convert line endings.
- Match the existing plain-script style: flat imports (`from music import *` in the pipeline, explicit imports in `server.py`/`library.py`), module-level globals (e.g. `ytmusic`), no type hints outside Pydantic request models. Classes are only for framework/state needs (`JobLog`, the FastAPI app object, Pydantic models).
- Logging: use `api/logger.get_logger(__name__)` in each module; `logger.info()` / `logger.warning()` / `logger.error()` replace `print`. Console + rotating file (`logs/app.log`, 5 MB, 3 backups) via `logger.setup_logging()` at entry points (`main.py`, `server.py`).
- Frontend style: Vue 3 `<script setup>`, Tailwind utility classes in templates, shared colors in the `@theme` block of `frontend/src/style.css`; keep all API calls under `/api` so the Vite proxy works.
- When changing behavior, also update the README's claims and this file's gotchas if they stop being true.

## Git Workflow

- **Dopo ogni modifica significativa che completa un task o un sotto-task, esegui automaticamente un commit.**
- Usa messaggi di commit chiari e descrittivi, seguendo la specifica Conventional Commits (es. `feat: ...`, `fix: ...`, `refactor: ...`).
- Esegui prima `git add -A` per includere tutte le modifiche.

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
