# yt-music-downloader

> formerly LinkThatArtist

Download an artist's discography from MusicBrainz as tagged MP3 files, then browse and play it in a local Spotify-style web app. The Python backend lives in `api/`; the Vue app lives in `frontend/`.

## Features

- **Discography search** — start from a YouTube URL or an artist name; MusicBrainz resolves the artist and its Album/Single release groups, and results are cached in SQLite for instant repeat searches.
- **Background search & notifications** — slow artist searches queue in a dedicated worker with duplicate suppression; the header bell polls for finished searches and downloads with an unread badge, dropdown, and toast that opens the cached preview.
- **Selective downloads** — preview releases and tracks, then download whole albums, single-only tracks, or a hand-picked selection via `ytmusicapi` + `yt-dlp`.
- **Local library** — browse by artist, album, or search; tracks stream from the backend with HTTP Range support.
- **Web player** — queue management, shuffle, repeat, volume/mute persistence, keyboard shortcuts, Media Session controls, and a centered Song Detail modal.
- **Favorites and playlists** — Liked Songs, custom playlists with rename/reorder, and canonical track keys shared across every view.
- **Synced lyrics** — on-demand LRCLIB lookup with synced-line highlighting and click-to-seek, plus plain/empty/instrumental fallbacks.
- **Metadata enrichment** — MusicBrainz genres, credits, release info, and artist tags; optional Last.fm artist bios, images, top tags, and similar artists.
- **Staging → library copy** — keep downloads in local staging and atomically copy finished MP3s to a separate library root, including SMB/UNC shares for Jellyfin.

## Quick start

From the repo root, in two terminals:

```sh
# Terminal 1 — API backend
pip install -r api/requirements.txt
python api/server.py

# Terminal 2 — Vue frontend
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` to the FastAPI backend on `127.0.0.1:8000` (interactive docs at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)), so start the backend first. The SPA loads the library, plays tracks, and queues downloads; the list refreshes automatically when a download completes.

## Configuration

The backend reads `api/config.toml` when present. Copy `api/config.example.toml` to `api/config.toml` and edit it, or point `LTA_CONFIG` at another file. Relative paths resolve from the repo root. Precedence is CLI flags > environment variables > file > defaults. `api/config.toml` is gitignored.

| Section | Keys |
| --- | --- |
| `[server]` | `host`, `port`, `cors_origins` |
| `[paths]` | `staging_dir` (default `downloads/`; `~/Music/LinkThatArtist` when packaged), `library_dir` (empty means staging), `db_path` (default `library.db`), `logs_dir` (default `logs/`) |
| `[library]` | `copy_to_library`, `delete_staging_after_copy`, `copy_existing` (`skip` or `overwrite`) |
| `[lyrics]` | `provider` (`lrclib`), `user_agent` (sent to LRCLIB), `timeout` (seconds, default 8) |
| `[metadata]` | `mb_user_agent` (sent to MusicBrainz), `lastfm_api_key` (optional; empty means MusicBrainz-only metadata), `cache_ttl_days` (default 30), `enrich_batch` (default 20) |

Environment overrides: `LTA_STAGING_DIR` (legacy alias `LTA_DOWNLOAD_ROOT`), `LTA_LIBRARY_DIR`, `LTA_DB_PATH`, `LTA_LOGS_DIR`, `LTA_COPY_TO_LIBRARY`, `LTA_CORS_ORIGINS`, `LTA_LYRICS_PROVIDER`, `LTA_LYRICS_USER_AGENT`, `LTA_LYRICS_TIMEOUT`, `LTA_MB_USER_AGENT`, `LTA_LASTFM_API_KEY`, `LTA_METADATA_CACHE_TTL_DAYS`, `LTA_ENRICH_BATCH`.

## Storage, SMB and Jellyfin

Downloads are written to `staging_dir`, while the app scans `library_dir`. With `copy_to_library = true`, every tagged MP3 is copied to `<library_dir>/<Artist>/<Album>/<Track>.mp3` after download. The copy is written to `Track.mp3.tmp` in the destination folder and then renamed atomically, so partial files never appear in the library, even across volumes.

- `copy_existing = "skip"` keeps an existing library file; `"overwrite"` replaces it.
- `delete_staging_after_copy = true` removes the local staging file only after a successful copy.
- If the share is unavailable, permissions fail, or the disk is full, the file stays in staging, a warning is logged, and the download job still succeeds.

On Windows, set `library_dir` to a mapped drive (`Z:/Music/yt-music-downloader`) or a UNC path (`'\\NAS\Music\yt-music-downloader'`). In WSL, use the mounted path (`/mnt/z/Music/yt-music-downloader`).

To copy an existing staging tree, or to retry after the share comes back:

```sh
python api/main.py --sync-library --library "Z:/Music/yt-music-downloader"
```

`--sync-library` preserves the `<Artist>/<Album>/<Track>.mp3` layout, respects `copy_existing`, reports `copied/skipped/errors`, and leaves staging in place. There is no direct Jellyfin integration: trigger a library scan manually, or schedule one in Jellyfin after the sync.

## CLI

```sh
python api/main.py "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
python api/main.py --artist "Eminem"
python api/main.py --artist "Eminem" --list
```

- `--artist NAME` skips the YouTube title lookup and searches MusicBrainz directly.
- `--list` prints YouTube links without downloading.
- `-o DIR` / `--output DIR` changes the staging directory (default from config, `downloads/` when unset).
- `--library PATH` overrides `library_dir` for this run.
- `--sync-library` copies all staged MP3s to the library and exits; it respects `copy_existing` and leaves staging intact.
- `--enrich` backfills missing/stale metadata for library tracks (and their artists/albums), logs an enriched/skipped/errors/migrated report, and exits.

Files go to `<output>/<Artist>/<Album>/<Track>.mp3` at 320 kbps. Existing MP3s are skipped. Album release groups are downloaded by album; single-only tracks go to `<Artist>/Singles/`, and tracks already present on an album are skipped. EPs are skipped. Recordings under 60 seconds and titles containing skip keywords (interlude, skit, intro, outro, remix, album, remastered) are filtered out.

Every new download is tagged with MusicBrainz metadata (title, artist, album artist, album, track/total, disc/total, year) and front cover art from the Cover Art Archive when one exists. Existing untagged MP3s are tagged too when a download run finds them. Source audio is already lossy, so 320 kbps MP3 is the best MP3 output, not lossless.

## API backend

The FastAPI backend scans the library, streams tracks with HTTP Range support, serves embedded covers, previews an artist's releases, queues downloads by artist name, YouTube URL, or selected tracks, enriches metadata from MusicBrainz and optionally Last.fm, and stores favorites, playlists, lyrics, and metadata caches in SQLite (`library.db`, gitignored; delete it to refresh the cache). Interactive docs are at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

- **Search and downloads**: `POST /api/search` with `{"target": "Adele"}` returns 200 `{id, artist, releases}` with type, year, cover URL, and tracks (each with `is_downloaded`) when cached, or 202 `{"job": ..., "queued": true}` when the lookup is queued in the background (duplicate queued/running targets are deduped case-insensitively). The search job finishes with `result: {artist, releases, tracks}` or `error: "Artist not found"`, creates a `search_done` / `search_error` notification, and is visible in `GET /api/jobs` with `mode`, `target`, `state`, `result`, `error`, and logs. `POST /api/download` accepts `{"mode": "artist" | "url", "target": "..."}` or `{"mode": "selection", "tracks": [{"title", "album", "artist"}]}` and returns 202 with a queued job; download jobs create `download_done` / `download_error` notifications. `GET /api/jobs` lists the latest 20 jobs with logs.
- **Notifications**: `GET /api/notifications` returns `{notifications, unread}` (newest 50, with `type`, `title`, `body`, `job_id`, `artist`, `created_at`, `read_at`); `POST /api/notifications/{id}/read` marks one read and `POST /api/notifications/read-all` marks all read.
- **Library and favorites**: `GET /api/library` returns `{tracks, count, root}`; each track includes `track_key`, `relpath`, `favorited`, `type`, `year`, `release_date`, `label`, `genres`, and `cover_url`. `track_key` is the MusicBrainz recording ID when cached metadata matches, otherwise `local:<relative path>`; legacy `id` stays the relative path. `GET /api/stream/{path}` serves audio with Range support; `GET /api/cover?track=<id>` returns cover bytes. `GET /api/favorites` lists liked canonical keys; `POST` / `DELETE /api/favorites/{track_key}` add/remove one (idempotent, legacy paths normalized).
- **Tracks, lyrics, artists and enrichment**: `GET /api/tracks/{track_key}` returns full detail (`track_key`, `track`, `title`, `artist`, `album`, `cover`, `cover_url`, `favorited`, `has_lyrics`, `release_date`, `label`, `country`, `isrc`, `credits`, `genres`, `artist_bio`, `similar_artists`, `artist_image_url`, etc.). `GET /api/tracks/{track_key}/lyrics` returns `{track_key, provider, synced, plain, instrumental, has_word_sync, source_url}` from SQLite cache or LRCLIB on first request (404 when unavailable). `GET /api/artists/{artist_id}` accepts an MBID or artist name and returns bio, image, genres, similar artists, albums, and `lastfm_configured`. `POST /api/enrich` accepts `{track_key}`, `{artist_id}`, `{album_id}`, or an empty body for a capped library backfill (optional `"force": true` bypasses the TTL) and runs in the background; `GET /api/enrich/status` reports `{state, running, started, finished, total, done, errors, current, report}`.
- **Playlists**: `GET /api/playlists` lists `{id, name, track_count}`; `POST /api/playlists` creates one; `PATCH /api/playlists/{id}` renames; `DELETE /api/playlists/{id}` deletes. `GET /api/playlists/{id}` returns `{id, name, tracks}` resolved against the scanned library in order (missing tracks are skipped). `POST /api/playlists/{id}/tracks` appends idempotently, `DELETE /api/playlists/{id}/tracks/{track_id}` removes and compacts, and `PUT /api/playlists/{id}/order` reorders (400 unless IDs match exactly). Empty names/track IDs return 400; missing playlists/tracks return 404.

Run one backend worker process: jobs live in memory and a restart drops queued/running jobs. `--host 0.0.0.0` exposes the API on your LAN; there is no login, so keep it to trusted networks. `--port 8000` changes the port and `--reload` enables auto-reload in development. CORS defaults to the Vite dev/preview origins on ports 5173 and 4173; change it in `api/config.toml` or with `LTA_CORS_ORIGINS`.

## Frontend

Vue 3 + Vite + Tailwind CSS v4 with a Spotify-style dark theme, locally bundled Space Grotesk (display) and Inter (body) via Fontsource, editorial header spacing, 12px tabular metadata, and cover-first cards. The sidebar switches between Home (all tracks, with Play/Shuffle), Liked Songs (favorited tracks, with Play/Shuffle), Artists (artist cards, then album cards), Playlists, and an album view, and includes a Playlists section with "New playlist" plus clickable rows with track counts. The top search bar filters artists, albums, and songs into a dedicated results view. Artist and album cards use `#181818` panels with white/10 hairlines, 20px padding, a 2px cover lift and 1.02 in-mask zoom on hover/focus-within, and a hover/focus-revealed green play button; missing artwork falls back to initials or a larger note icon on a hashed gradient. PlaylistView shows a renameable title, Play/Shuffle, arrow-only reordering, remove buttons, hearts, and an empty state; below `sm` an Edit/Done toggle reveals the per-row reorder and remove controls while the heart stays visible. Track rows have an add-to-playlist menu (existing playlists + "New playlist") and an optimistic favorite heart.

The Add music panel previews an artist's releases and lets you download whole albums or individual tracks, marking tracks already in the library with a green check (selection disabled to avoid duplicates). Searches are non-blocking: cached previews open immediately, while queued searches clear the input, keep the form usable, and appear in a compact "Search queue" list until the notification arrives. The header's notification bell shows an unread badge and opens a dropdown of search/download notifications (unread highlight, relative time, click to mark read and open a ready artist's preview, "Mark all as read"); polling runs every 5 seconds only while the tab is visible, and newly arrived notifications also appear as a bottom-right toast with an "Apri" action and ~8 s auto-dismiss. AlbumView pairs a cover-first 208px/240px header with release metadata, genre chips, and Play/Shuffle, and its rows reveal the play cue on hover and keyboard `focus-visible`. The bottom player has previous/play/next, shuffle, repeat (off/all/one), volume slider and mute saved in `localStorage`, keyboard shortcuts (`Space` play/pause when focus is not on an interactive control, `ArrowLeft`/`ArrowRight`), dynamic page title, and OS media controls via the Media Session API. A queue drawer opens beside the transport controls with jump, remove, and up/down reorder. The player's cover, title, and artist form one clickable block that opens the Song Detail modal without restarting playback, preferring `cover_url`, then the embedded cover, then the gradient fallback. Interactive controls use 40px hit areas (44px on touch), 2px accent focus rings, shared inline SVG icons, and respect `prefers-reduced-motion` (dropping translate/zoom and smooth scroll while keeping color/opacity transitions).

Clicking a track (or the player's cover/title/artist block) opens a centered Song Detail modal: a blurred backdrop behind a 90vh, `max-w-5xl` panel that becomes a full-screen single-column sheet on small screens. On desktop the left column leads with a cover-first artwork block and a Space Grotesk display title, then clickable artist/album links (which close the modal and navigate), type/year/release-date/label chips, heart, add-to-playlist menu, queue button, track details, genre chips, credits, an "Update metadata" button that auto-triggers for un-enriched tracks (reading "Updating..." only while polling, then returning to "Update metadata"), and a compact artist bio clamped to four lines with "Mostra tutto"/"Mostra meno" plus similar-artist pills. The right column is a dedicated lyrics panel that loads on demand from `/api/tracks/{track_key}/lyrics`, highlights and scrolls the current synced line, seeks on click, and falls back to plain lyrics or loading/empty/instrumental/error states. Changing tracks while the modal is open updates it in place. Focus moves to the close button and is trapped inside the modal; Escape, the close button, or an outside click closes it and returns focus to the opener. AlbumView and ArtistsView show release dates, labels, genre chips, portraits, bios (clamped to four lines with "Mostra tutto"/"Mostra meno" and no nested scroll), and similar artists with Last.fm-disabled/empty states; missing or failed artist images fall back to initials on the hashed gradient, and the Last.fm key note is a quiet 12px muted line.

`npm test` runs the queue-logic tests with Node's built-in test runner. `npm run build` writes the production bundle to `frontend/dist`; `npm run preview` serves it on port 4173.

## Requirements

- Python 3.10+ and `pip install -r api/requirements.txt`
- Node.js `^20.19.0 || >=22.12.0` and npm; `cd frontend && npm install`
- FFmpeg is provided by `imageio-ffmpeg`; no system FFmpeg is needed.
- No accounts or authentication: run it on your machine or a trusted LAN.
- Packaging for the API + frontend split is not set up yet; run the backend and frontend separately with the commands above.

## Legal disclaimer

`yt-music-downloader` is a personal, local-first tool. The repository contains only source code; it does not include, host, or distribute any audio, video, lyrics, or other copyrighted material.

### Intended use

The project is provided for educational purposes and for personal use with content you are entitled to download, for example:

- your own audio/video uploads;
- content released under Creative Commons or in the public domain;
- content you have explicit permission to download;
- personal backups where your local law allows private copying.

### Your responsibility

Downloading content from third-party services may be restricted by their terms of service and by copyright law in your country. By using this software you acknowledge that:

- you are solely responsible for how you use it and for complying with the terms of service of YouTube, MusicBrainz, Last.fm, LRCLIB, Cover Art Archive, and any other service it queries;
- you must not use it to infringe copyright, redistribute protected works, or circumvent technological protection measures;
- the maintainers do not condone piracy and do not provide support for unlawful use.

### Third-party services and libraries

This project is not affiliated with, endorsed by, or sponsored by YouTube, Google, MusicBrainz, Last.fm, LRCLIB, or Cover Art Archive. It relies on open-source libraries (such as `yt-dlp`, `ytmusicapi`, `musicbrainzngs`) and public APIs; their availability, terms, and rate limits are outside the control of this project.

This disclaimer is not legal advice. Copyright and terms-of-service rules differ by jurisdiction; consult a qualified lawyer if you plan to distribute the software publicly or commercially.

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
