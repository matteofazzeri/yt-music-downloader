# LinkThatArtist

Download an artist's album discography from MusicBrainz as tagged MP3 files, then browse and play it in a local Spotify-style web app. The Python backend lives in `api/`; the Vue app lives in `frontend/`.

## Run locally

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

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` to the FastAPI backend on `127.0.0.1:8000`, so start the backend first. The SPA loads the library, plays tracks, and queues downloads; the list refreshes automatically when a download completes.

## Configuration

The backend reads `api/config.toml` when present; copy `api/config.example.toml` to create it, or point `LTA_CONFIG` at another file. Relative paths resolve from the repo root. Precedence is CLI flags > environment variables > file > defaults.

- `[server]`: `host`, `port`, `cors_origins`.
- `[paths]`: `staging_dir` (local download target, default `downloads/`), `library_dir` (what the app and Jellyfin scan; empty means staging), `db_path` (default `library.db`), `logs_dir` (default `logs/`).
- `[library]`: `copy_to_library` (copy tagged downloads from staging to library), `delete_staging_after_copy`, `copy_existing` (`skip` or `overwrite`).
- `[lyrics]`: `provider` (`lrclib`), `user_agent` (sent to LRCLIB), `timeout` (seconds, default 8).
- `[metadata]`: `mb_user_agent` (sent to MusicBrainz), `lastfm_api_key` (optional; empty means MusicBrainz-only metadata), `cache_ttl_days` (default 30, applies to cached and negative lookups), `enrich_batch` (max tracks per API backfill, default 20).
- Environment overrides: `LTA_STAGING_DIR` (legacy alias `LTA_DOWNLOAD_ROOT`), `LTA_LIBRARY_DIR`, `LTA_DB_PATH`, `LTA_LOGS_DIR`, `LTA_COPY_TO_LIBRARY`, `LTA_CORS_ORIGINS`, `LTA_LYRICS_PROVIDER`, `LTA_LYRICS_USER_AGENT`, `LTA_LYRICS_TIMEOUT`, `LTA_MB_USER_AGENT`, `LTA_LASTFM_API_KEY`, `LTA_METADATA_CACHE_TTL_DAYS`, `LTA_ENRICH_BATCH`.

`api/config.toml` is gitignored.

## Storage, SMB and Jellyfin

Downloads are written to `staging_dir`, while the app scans `library_dir`. With `copy_to_library = true`, every tagged MP3 is copied to `<library_dir>/<Artist>/<Album>/<Track>.mp3` after download. The copy is written to `Track.mp3.tmp` in the destination folder and then renamed atomically, so partial files never appear in the library even across volumes.

- `copy_existing = "skip"` keeps an existing library file; `"overwrite"` replaces it.
- `delete_staging_after_copy = true` removes the local staging file only after a successful copy.
- If the share is unavailable, permissions fail, or the disk is full, the file stays in staging, a warning is logged, and the download job still succeeds.

On Windows, run the backend with `library_dir` on a mapped drive (`Z:/Music/LinkThatArtist`) or a UNC path (`'\\NAS\Music\LinkThatArtist'`). In WSL, use the mounted path (`/mnt/z/Music/LinkThatArtist`).

To copy an existing staging tree, or to retry after the share comes back:

```sh
python api/main.py --sync-library --library "Z:/Music/LinkThatArtist"
```

`--sync-library` preserves the `<Artist>/<Album>/<Track>.mp3` layout, respects `copy_existing`, reports `copied/skipped/errors`, and leaves staging in place. There is no direct Jellyfin integration: trigger a library scan manually, or schedule one in Jellyfin after the sync.

## API backend

The backend scans the library, streams tracks with HTTP Range support, serves embedded covers, previews an artist's releases, queues downloads by artist name, YouTube URL, or a selected list of tracks, enriches metadata from MusicBrainz and optionally Last.fm, and stores custom playlists in SQLite. Interactive docs are at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

- `POST /api/search` with `{"target": "Adele"}` returns the artist's release groups with type, year, cover URL, and tracks (each with `is_downloaded`) without downloading anything. MusicBrainz is throttled to about one request per second, so large catalogs take a while the first time; results are cached in `library.db` (gitignored) and repeat searches are instant. Delete `library.db` to refresh the cache.
- `GET /api/library` adds `track_key`, `relpath`, `favorited` (boolean), `type`, `year`, `release_date`, `label`, `genres`, and `cover_url` to every track. `track_key` is the MusicBrainz recording ID when the track matches cached metadata, otherwise `local:<relative path>`; legacy `id` stays the relative path for compatibility. `GET /api/favorites` lists liked canonical track keys; `POST` / `DELETE /api/favorites/{track_key}` add or remove one (idempotent, legacy path IDs are normalized to the canonical key, and startup migrates existing favorite/playlist references).
- `GET /api/tracks/{track_key}` returns track detail (`track_key`, `track`, `title`, `artist`, `album`, `cover`, `cover_url`, `favorited`, `has_lyrics`, `release_date`, `label`, `country`, `isrc`, `credits`, `genres`, `artist_bio`, `similar_artists`, `artist_image_url`) for a canonical key or legacy path. `GET /api/tracks/{track_key}/lyrics` returns `{track_key, provider, synced: [{time_ms, text}], plain, instrumental, has_word_sync, source_url}` from the SQLite `lyrics` cache, fetching from LRCLIB (`https://lrclib.net/api/get`) on first request; unavailable lyrics return 404.
- `GET /api/artists/{artist_id}` accepts a MusicBrainz artist ID or artist name and returns `{artist_id, name, bio, image_url, country, area, genres, similar_artists, albums, lastfm_configured}`. `POST /api/enrich` with `{"track_key": "..."}`, `{"artist_id": "..."}`, `{"album_id": "..."}`, or an empty body (library backfill, capped at `enrich_batch`) returns 202 immediately and runs a background worker; optionally pass `"force": true` to bypass the metadata TTL. `GET /api/enrich/status` reports `{state, running, started, finished, total, done, errors, current, report}`.
- Metadata enrichment persists in SQLite tables `track_meta`, `genres`, `track_genres`, `artist_meta`, and `album_meta`, with a TTL-based negative cache. MusicBrainz supplies recordings/releases/tags/credits, release-group labels/dates, and artist tags; Last.fm adds artist bios, images, top tags, similar artists, and track tags when `lastfm_api_key` is set. Without a Last.fm key the app still enriches from MusicBrainz, leaving bio/image/similar-artist fields empty. Local library tracks are matched to a MusicBrainz recording on first enrichment; favorites, playlist entries, lyrics, track metadata, and genres are migrated to the recording MBID so the local path continues resolving through the stored alias.
- `POST /api/download` with `{"mode": "selection", "tracks": [{"title": "...", "album": "...", "artist": "..."}]}` queues only those tracks.
- Playlists live in SQLite (`playlists` and `playlist_tracks`). `GET /api/playlists` lists `{id, name, track_count}`; `POST /api/playlists` with `{"name": "..."}` creates one; `PATCH /api/playlists/{id}` renames it; `DELETE /api/playlists/{id}` deletes it. `GET /api/playlists/{id}` returns `{id, name, tracks}` with tracks resolved against the scanned library in playlist order (IDs no longer in the library are skipped); playlist tracks are matched and stored by canonical `track_key` (legacy path IDs normalize to it). `POST /api/playlists/{id}/tracks` with `{"track_id": "..."}` appends idempotently, `DELETE /api/playlists/{id}/tracks/{track_id}` removes and compacts positions, and `PUT /api/playlists/{id}/order` with `{"track_ids": [...]}` reorders, returning 400 unless the IDs match the playlist exactly. Empty names/track IDs return 400; missing playlists return 404.

- `-o DIR` / `--downloads DIR` overrides the staging directory (default from config: `downloads/` when running from source, `~/Music/LinkThatArtist` when packaged). The scanned library is `library_dir` from config, falling back to the staging directory.
- `--host 0.0.0.0` exposes it on your LAN. There is no login, so keep it to trusted networks.
- `--port 8000` changes the port; `--reload` enables auto-reload for development.
- CORS allows the Vite dev/preview origins on ports 5173 and 4173; change them in `api/config.toml` or with `LTA_CORS_ORIGINS`. Run one worker process: jobs are kept in memory.

## Frontend

Vue 3 + Vite + Tailwind CSS v4 with a Spotify-style dark theme. `App.vue` fetches the library once and groups it by artist and album. The sidebar switches between Home (all tracks), Liked Songs (favorited tracks, with Play/Shuffle), Artists (artist cards, then album cards), Playlists, and an album view, and includes a Playlists section with a "New playlist" prompt plus clickable playlist rows with track counts; the top search bar filters artists, albums, and songs into a dedicated results view. PlaylistView shows a renameable title, Play/Shuffle, arrow-only up/down reordering, remove buttons, hearts, and a clear empty state. Every track row in Home, album, search, and Liked Songs has an add-to-playlist icon that opens a menu of existing playlists plus "New playlist". The Add music panel previews an artist's releases and lets you download whole albums or individual tracks, marking tracks already in the library with a green check (selection disabled to avoid duplicate downloads). The bottom player has previous/play/next, shuffle, and repeat (off/all/one) controls, a volume slider and mute button saved in `localStorage`, keyboard shortcuts (`Space`, `ArrowLeft`, `ArrowRight`), dynamic page title, and OS media controls via the Media Session API. The currently playing track is highlighted with a tonal fill and a green ♪ in Home, album, search, artists, and preview views; the matching artist/album card gets a subtle accent ring. Every track row in Home, album, search, and Liked Songs has a heart that toggles the favorite optimistically (green filled when liked, muted outline otherwise). AlbumView has a primary Play and a secondary Shuffle action, plus the release type (Album/Single/Singles), year, release date, label, genre chips, pluralized track count, total duration, and cover art (album-cache `cover_url` first, then embedded art, then a gradient). SearchView album cards use the same cover order. ArtistsView shows untruncated two-line meta ("N albums" / "N tracks") with correct pluralization, and card play buttons appear on hover or keyboard focus. Selecting an artist shows a profile well with portrait, bio, genre chips, clickable similar artists, and clear Last.fm-disabled/empty states, followed by album cards. Library and album rows no longer show "downloaded" checkmarks; those remain only in the preview modal. A queue button beside the transport controls opens a right drawer with the play order: click a track to jump to it, remove non-playing tracks, reorder with ↑/↓, and close with Esc or ×. Clicking a track row in Home, Liked Songs, album, playlist, or search starts playback and opens a non-modal Song Detail drawer inset from the right edge above the player; clicking the Player's track title opens it for the current track without restarting playback. The drawer shows the cover, white title, clickable artist and album links (to ArtistsView/AlbumView), type/year/release-date/label chips, track details, genre chips, credits, an Update metadata button that auto-triggers for un-enriched tracks and polls enrichment progress, the heart, the add-to-playlist menu, and a queue button. An artist section shows portrait/bio plus clickable similar artists (or "Artist bio requires a Last.fm API key." when unavailable). Its lyrics panel loads on demand from `/api/tracks/{track_key}/lyrics`, highlights the current synced line, scrolls it into view, seeks playback when a line is clicked, falls back to plain lyrics, and shows loading, empty, instrumental, and error states. Escape or an outside click closes the drawer and returns focus to its opener.

`npm test` runs the queue-logic tests with Node's built-in test runner. `npm run build` writes the production bundle to `frontend/dist`; `npm run preview` serves it on port 4173.

## CLI

```sh
python api/main.py "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
python api/main.py --artist "Eminem"
python api/main.py --artist "Eminem" --list
```

- `--artist NAME` skips the YouTube title lookup and searches MusicBrainz directly.
- `--list` prints YouTube links without downloading.
- `-o DIR` changes the staging directory (default `staging_dir` from config, `downloads` when unset).
- `--library PATH` overrides `library_dir` for this run.
- `--sync-library` copies all staged MP3s to the library and exits; it respects `copy_existing` and leaves staging intact.
- `--enrich` backfills metadata for library tracks (and their artists/albums), logs an enriched/skipped/errors/migrated report, and exits.

Files go to `<output>/<Artist>/<Album>/<Track>.mp3`, encoded at 320 kbps. Existing MP3s are skipped. Album release groups are downloaded normally; single-only tracks go to `<Artist>/Singles/`, and tracks already present on an album are skipped. EPs are skipped.

Every new download is tagged with MusicBrainz metadata (title, artist, album artist, album, track/total, disc/total, year) and front cover art from the Cover Art Archive when one exists. Existing untagged MP3s are tagged too when a download run finds them. Source audio is already lossy, so 320 kbps MP3 is the best MP3 output, not lossless.

## Packaging

Packaging is not set up for the API + frontend split yet. Run the backend and frontend separately with the commands above.

## Requirements

- Python 3.10+
- Node.js `^20.19.0 || >=22.12.0` and npm for the frontend
- `pip install -r api/requirements.txt`
- `cd frontend && npm install`
- FFmpeg is provided by `imageio-ffmpeg`; no system FFmpeg is needed.
