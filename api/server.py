"""yt-music-downloader REST API."""

import argparse
import os
import queue
import sys
import threading
import time
import traceback
from contextlib import asynccontextmanager, redirect_stdout
from pathlib import Path
from urllib.parse import quote

import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from config import (
    COPY_EXISTING,
    COPY_TO_LIBRARY,
    CORS_ORIGINS,
    DELETE_STAGING_AFTER_COPY,
    ENRICH_BATCH,
    LASTFM_API_KEY,
    LIBRARY_DIR,
    LIBRARY_ROOT,
    SERVER_HOST,
    SERVER_PORT,
    STAGING_DIR,
)
from database import (
    add_favorite,
    add_notification,
    add_track_to_playlist,
    create_playlist,
    delete_playlist,
    get_album_metadata,
    get_cached_artist,
    get_favorites,
    get_local_track_mapping,
    get_lyrics,
    get_playlist,
    get_track_genres,
    get_track_meta,
    get_track_metadata,
    init_db,
    list_notifications,
    list_playlists,
    mark_all_notifications_read,
    mark_notification_read,
    migrate_track_ids,
    remove_favorite,
    remove_track_from_playlist,
    rename_playlist,
    reorder_playlist,
    save_artist_to_db,
    save_lyrics,
    unread_count,
)
from library import JobLog, _media_path, _read_cover, scan_library
from logger import get_logger, setup_logging
from lyrics import fetch_lyrics, parse_lrc
from metadata import (
    artist_payload,
    credits_from_raw,
    enrich_album,
    enrich_artist,
    enrich_backfill,
    enrich_track,
    parse_raw,
    resolve_artist_id,
)

API_DIR = Path(__file__).resolve().parent

logger = get_logger(__name__)

STAGING_ROOT = STAGING_DIR


@asynccontextmanager
async def lifespan(app):
    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    LIBRARY_ROOT.mkdir(parents=True, exist_ok=True)
    init_db()
    try:
        mapping = {}
        for track in _scan_tracks():
            key = track["track_key"]
            for legacy in (
                track["relpath"],
                track["id"],
                "local:" + track["relpath"],
            ):
                if legacy != key:
                    mapping[legacy] = key
        changed = migrate_track_ids(mapping)
        if changed:
            logger.info(
                "Migrated %d track references to canonical track keys", changed
            )
    except Exception as e:
        logger.warning("Could not migrate track references: %s", e)
    yield


app = FastAPI(
    title="yt-music-downloader API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    target: str = ""


class SelectionTrack(BaseModel):
    title: str
    album: str = ""
    artist: str


class DownloadRequest(BaseModel):
    mode: str = "artist"
    target: str = ""
    tracks: list[SelectionTrack] = []


class PlaylistRequest(BaseModel):
    name: str = ""


class PlaylistTrackRequest(BaseModel):
    track_id: str = ""


class PlaylistOrderRequest(BaseModel):
    track_ids: list[str] = []


class EnrichRequest(BaseModel):
    track_key: str = ""
    artist_id: str = ""
    album_id: str = ""
    force: bool = False


_jobs = {}
_job_queue = queue.Queue()
_job_lock = threading.RLock()
_job_counter = 0
_worker_started = False

_search_queue = queue.Queue()
_search_worker_started = False

_enrich_lock = threading.Lock()
_enrich_status = {
    "state": "idle",
    "running": False,
    "started": None,
    "finished": None,
    "total": 0,
    "done": 0,
    "errors": 0,
    "current": "",
    "report": {},
}


def configure_library(path):
    global LIBRARY_ROOT, STAGING_ROOT

    STAGING_ROOT = Path(path).expanduser().resolve()
    os.environ["LTA_STAGING_DIR"] = str(STAGING_ROOT)
    # Legacy alias, still honored when uvicorn reloads the app in a child process.
    os.environ["LTA_DOWNLOAD_ROOT"] = str(STAGING_ROOT)

    if LIBRARY_DIR is None:
        LIBRARY_ROOT = STAGING_ROOT

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)


def _job_json(job, include_log=True):
    data = {
        "id": job["id"],
        "mode": job["mode"],
        "target": job["target"],
        "state": job["state"],
        "created": job["created"],
        "started": job["started"],
        "finished": job["finished"],
        "result": job.get("result"),
        "error": job.get("error"),
    }

    if include_log:
        data["log"] = job["_log"].getvalue()[-6000:]

    return data


def _run_download(mode, target, staging_root, library_root, tracks=None):
    from main import download_artist, download_from_url, download_selection

    options = {
        "library_dir": library_root,
        "copy_to_library": COPY_TO_LIBRARY,
        "delete_staging_after_copy": DELETE_STAGING_AFTER_COPY,
        "copy_existing": COPY_EXISTING,
    }

    if mode == "artist":
        download_artist(target, staging_root, **options)
    elif mode == "selection":
        download_selection(tracks or [], staging_root, **options)
    else:
        download_from_url(target, staging_root, **options)


def _worker_loop():
    while True:
        job_id = _job_queue.get()

        try:
            with _job_lock:
                job = _jobs.get(job_id)
                if not job:
                    continue
                job["state"] = "running"
                job["started"] = time.time()

            state = "error"
            try:
                with redirect_stdout(job["_log"]):
                    _run_download(
                        job["mode"],
                        job["target"],
                        str(STAGING_ROOT),
                        str(LIBRARY_ROOT),
                        job.get("tracks"),
                    )
                state = "done"
            except Exception:
                job["_log"].write(traceback.format_exc())
            finally:
                with _job_lock:
                    job["state"] = state
                    job["finished"] = time.time()

            try:
                if state == "done":
                    add_notification(
                        "download_done",
                        "Download complete",
                        job["target"],
                        job_id=job["id"],
                    )
                else:
                    add_notification(
                        "download_error",
                        "Download failed",
                        job["target"],
                        job_id=job["id"],
                    )
            except Exception as error:
                logger.warning("Could not save download notification: %s", error)
        finally:
            _job_queue.task_done()


def _search_worker_loop():
    while True:
        job_id = _search_queue.get()

        try:
            with _job_lock:
                job = _jobs.get(job_id)
                if not job:
                    continue
                job["state"] = "running"
                job["started"] = time.time()

            target = job["target"]
            job["_log"].write(f"Searching MusicBrainz for {target}...\n")
            state = "error"
            result = None
            error = None
            started = time.time()

            try:
                from music import preview_artist

                data = preview_artist(target)
                save_artist_to_db(data)
                releases = data.get("releases") or []
                track_count = sum(
                    len(release.get("tracks") or []) for release in releases
                )
                artist = data.get("artist") or target
                result = {
                    "artist": artist,
                    "releases": len(releases),
                    "tracks": track_count,
                }
                state = "done"
                elapsed = time.time() - started
                logger.info(
                    "Search completed for %s in %.1fs (%d releases, %d tracks)",
                    artist,
                    elapsed,
                    len(releases),
                    track_count,
                )
                job["_log"].write(
                    f"Found {len(releases)} releases ({track_count} tracks) "
                    f"in {elapsed:.1f}s\n"
                )
            except LookupError:
                error = "Artist not found"
                logger.warning("Search failed for %s: artist not found", target)
                job["_log"].write(f"{error}\n")
            except Exception as exc:
                error = str(exc) or "Search failed"
                logger.exception("Search failed for %s", target)
                job["_log"].write(f"{error}\n")
            finally:
                with _job_lock:
                    job["state"] = state
                    job["finished"] = time.time()
                    job["result"] = result
                    job["error"] = error

            try:
                if state == "done":
                    add_notification(
                        "search_done",
                        f"Search ready: {result['artist']}",
                        f"{result['releases']} releases · {result['tracks']} tracks",
                        job_id=job["id"],
                        artist=result["artist"],
                    )
                else:
                    add_notification(
                        "search_error",
                        f"Search failed: {target}",
                        error,
                        job_id=job["id"],
                        artist=target,
                    )
            except Exception as notification_error:
                logger.warning(
                    "Could not save search notification: %s", notification_error
                )
        finally:
            _search_queue.task_done()


def _ensure_worker():
    global _worker_started

    with _job_lock:
        if _worker_started:
            return
        _worker_started = True

    threading.Thread(target=_worker_loop, name="download-worker", daemon=True).start()


def _ensure_search_worker():
    global _search_worker_started

    with _job_lock:
        if _search_worker_started:
            return
        _search_worker_started = True

    threading.Thread(
        target=_search_worker_loop, name="search-worker", daemon=True
    ).start()


def _enqueue_job(job_id):
    _ensure_worker()
    _job_queue.put(job_id)


def _enqueue_search_job(job_id):
    _ensure_search_worker()
    _search_queue.put(job_id)


def _find_search_job(target):
    wanted = target.casefold()
    with _job_lock:
        for job in _jobs.values():
            if (
                job["mode"] == "search"
                and job["state"] in ("queued", "running")
                and job["target"].casefold() == wanted
            ):
                return job
    return None


def _enrich_snapshot():
    with _enrich_lock:
        snapshot = dict(_enrich_status)
        snapshot["report"] = dict(snapshot.get("report") or {})
        return snapshot


def _enrich_worker(kind, value, force=False):
    state = "done"
    done = 1
    errors = 0
    report = {}
    current = value or kind

    with _enrich_lock:
        _enrich_status["state"] = "running"

    try:
        if kind == "track":
            report = enrich_track(value, force=force)
            current = report.get("track_key") or value
            if report.get("status") == "error":
                errors = 1
        elif kind == "artist":
            report = enrich_artist(value, force=force)
            if report.get("status") == "error":
                errors = 1
        elif kind == "album":
            report = enrich_album(value, force=force)
            if report.get("status") == "error":
                errors = 1
        else:
            report = enrich_backfill(limit=ENRICH_BATCH)
            current = "Backfill"
            done = sum(
                int(report.get("tracks", {}).get(key, 0))
                for key in ("enriched", "skipped", "errors")
            )
            errors = sum(
                int(group.get("errors", 0))
                for group in report.values()
                if isinstance(group, dict)
            )
    except Exception as error:
        state = "error"
        errors = 1
        logger.warning("Metadata enrichment failed: %s", error)

    with _enrich_lock:
        _enrich_status.update({
            "state": state,
            "running": False,
            "finished": time.time(),
            "done": done,
            "errors": errors,
            "current": current,
            "report": report,
        })


def _start_enrich(kind, value, force=False):
    started = False
    with _enrich_lock:
        if not _enrich_status["running"]:
            _enrich_status.update({
                "state": "queued",
                "running": True,
                "started": time.time(),
                "finished": None,
                "total": 1 if kind != "backfill" else ENRICH_BATCH,
                "done": 0,
                "errors": 0,
                "current": value or kind,
                "report": {},
            })
            started = True

    if started:
        threading.Thread(
            target=_enrich_worker,
            args=(kind, value, force),
            name="metadata-worker",
            daemon=True,
        ).start()

    return _enrich_snapshot()


def _scan_tracks():
    tracks = scan_library(str(LIBRARY_ROOT))
    metadata = get_track_metadata()
    local_mapping = get_local_track_mapping()

    for track in tracks:
        relpath = track.get("relpath") or track["id"]
        track["relpath"] = relpath
        meta = metadata.get((
            track["artist"].casefold(),
            track["album"].casefold(),
            track["title"].casefold(),
        ))
        track["track_key"] = (
            meta["id"]
            if meta
            else local_mapping.get(relpath) or f"local:{relpath}"
        )
        if meta:
            track["artist_id"] = meta.get("artist_id")
            track["album_id"] = meta.get("album_id")

    return tracks


def _library_tracks():
    tracks = _scan_tracks()
    albums = get_album_metadata()
    favorites = set(get_favorites())

    for track in tracks:
        meta = albums.get((track["artist"].casefold(), track["album"].casefold()), {})
        cover_url = meta.get("cover_url")

        if not cover_url and meta.get("id"):
            cover_url = f"https://coverartarchive.org/release-group/{meta['id']}/front-500"

        track["type"] = meta.get("type")
        track["year"] = track["year"] or meta.get("year") or None
        track["cover_url"] = cover_url or None
        track["favorited"] = (
            track["track_key"] in favorites or track["id"] in favorites
        )
        track["stream"] = "/api/stream/" + quote(track["id"])
        track["cover"] = (
            "/api/cover?track=" + quote(track["id"])
            if track["has_cover"] else None
        )

        track_meta = get_track_meta(track["track_key"]) or {}
        track["release_date"] = track_meta.get("release_date") or ""
        track["label"] = track_meta.get("label") or ""
        track["genres"] = get_track_genres(track["track_key"])

    return tracks


def _track_aliases(tracks=None):
    lookup = {}
    for track in _library_tracks() if tracks is None else tracks:
        for alias in (
            track["track_key"],
            track["id"],
            track["relpath"],
            "local:" + track["relpath"],
        ):
            lookup.setdefault(alias, track)
    return lookup


def _canonical_key(raw):
    track = _track_aliases(_scan_tracks()).get(raw)
    return track["track_key"] if track else raw


def _lyrics_payload(track_key, row):
    synced = parse_lrc(row.get("synced_lrc"))
    plain = row.get("plain") or ""
    if not plain and synced:
        plain = "\n".join(line["text"] for line in synced)

    return {
        "track_key": track_key,
        "provider": row.get("provider"),
        "synced": synced,
        "plain": plain,
        "instrumental": bool(row.get("instrumental")),
        "has_word_sync": bool(row.get("has_word_sync")),
        "source_url": row.get("source_url"),
    }


def _track_detail_payload(track):
    key = track["track_key"]
    meta = get_track_meta(key) or {}
    raw = parse_raw(meta.get("raw_json"))
    artist_id = raw.get("artist_id") or track.get("artist_id") or ""
    artist = artist_payload(artist_id) if artist_id else None

    return {
        "track_key": key,
        "track": track,
        "title": track["title"],
        "artist": track["artist"],
        "album": track["album"],
        "cover": track["cover"],
        "cover_url": track["cover_url"],
        "favorited": track["favorited"],
        "has_lyrics": get_lyrics(key) is not None,
        "release_date": meta.get("release_date") or "",
        "label": meta.get("label") or "",
        "country": meta.get("country") or "",
        "isrc": meta.get("isrc") or "",
        "language": meta.get("language") or "",
        "credits": credits_from_raw(meta.get("raw_json")),
        "genres": get_track_genres(key),
        "artist_id": artist_id,
        "artist_bio": (artist or {}).get("bio") or "",
        "similar_artists": (artist or {}).get("similar_artists") or [],
        "artist_image_url": (artist or {}).get("image_url") or "",
        "lastfm_configured": bool(LASTFM_API_KEY),
        "metadata_fetched_at": meta.get("fetched_at"),
        "metadata_negative": bool(meta.get("negative")) if meta else False,
    }


def _artist_albums(artist_name):
    grouped = {}

    for track in _library_tracks():
        if track["artist"].casefold() != artist_name.casefold():
            continue

        album = grouped.get(track["album"])
        if not album:
            album = {
                "name": track["album"],
                "count": 0,
                "cover": None,
                "cover_url": None,
                "year": None,
                "type": None,
            }
            grouped[track["album"]] = album

        album["count"] += 1
        if not album["cover"] and track.get("cover"):
            album["cover"] = track["cover"]
        if not album["cover_url"] and track.get("cover_url"):
            album["cover_url"] = track["cover_url"]
        if not album["year"] and track.get("year"):
            album["year"] = track["year"]
        if not album["type"] and track.get("type"):
            album["type"] = track["type"]

    return sorted(grouped.values(), key=lambda item: item["name"].casefold())


@app.get("/api/library")
def library():
    tracks = _library_tracks()
    return {
        "tracks": tracks,
        "count": len(tracks),
        "root": str(LIBRARY_ROOT),
    }


@app.get("/api/favorites")
def favorites():
    ids = get_favorites()
    return {"favorites": ids, "count": len(ids)}


@app.post("/api/favorites/{track_id:path}")
def favorite(track_id: str):
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    key = _canonical_key(track_id)
    add_favorite(key)
    return {"track_id": key, "track_key": key, "favorited": True}


@app.delete("/api/favorites/{track_id:path}")
def unfavorite(track_id: str):
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    key = _canonical_key(track_id)
    remove_favorite(key)
    if key != track_id:
        remove_favorite(track_id)
    return {"track_id": key, "track_key": key, "favorited": False}


@app.get("/api/playlists")
def playlists():
    return list_playlists()


@app.post("/api/playlists")
def new_playlist(payload: PlaylistRequest):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="name must not be empty.")

    return create_playlist(name)


@app.get("/api/playlists/{playlist_id}")
def playlist_detail(playlist_id: int):
    playlist = get_playlist(playlist_id)
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")

    lookup = _track_aliases(_library_tracks())
    tracks = []
    seen = set()
    for track_id in playlist["track_ids"]:
        track = lookup.get(track_id)
        if track and track["track_key"] not in seen:
            tracks.append(track)
            seen.add(track["track_key"])
    return {"id": playlist["id"], "name": playlist["name"], "tracks": tracks}


@app.patch("/api/playlists/{playlist_id}")
def update_playlist(playlist_id: int, payload: PlaylistRequest):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="name must not be empty.")

    playlist = rename_playlist(playlist_id, name)
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    return playlist


@app.delete("/api/playlists/{playlist_id}")
def remove_playlist(playlist_id: int):
    if not delete_playlist(playlist_id):
        raise HTTPException(status_code=404, detail="Playlist not found")
    return {"id": playlist_id, "deleted": True}


@app.post("/api/playlists/{playlist_id}/tracks")
def add_playlist_track(playlist_id: int, payload: PlaylistTrackRequest):
    track_id = payload.track_id
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    key = _canonical_key(track_id)
    added = add_track_to_playlist(playlist_id, key)
    if added is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    return {
        "playlist_id": playlist_id,
        "track_id": key,
        "track_key": key,
        "added": added,
    }


@app.delete("/api/playlists/{playlist_id}/tracks/{track_id:path}")
def remove_playlist_track(playlist_id: int, track_id: str):
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    key = _canonical_key(track_id)
    removed = remove_track_from_playlist(playlist_id, key)
    if removed is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    if not removed and key != track_id:
        removed = remove_track_from_playlist(playlist_id, track_id)
    return {
        "playlist_id": playlist_id,
        "track_id": key,
        "track_key": key,
        "removed": removed,
    }


@app.put("/api/playlists/{playlist_id}/order")
def reorder_playlist_tracks(playlist_id: int, payload: PlaylistOrderRequest):
    track_ids = [_canonical_key(track_id) for track_id in payload.track_ids]
    try:
        ordered = reorder_playlist(playlist_id, track_ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if ordered is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    return {"playlist_id": playlist_id, "track_ids": ordered}


@app.get("/api/tracks/{track_key:path}/lyrics")
def track_lyrics(track_key: str):
    lookup = _track_aliases(_library_tracks())
    track = lookup.get(track_key)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    key = track["track_key"]
    cached = get_lyrics(key)
    if cached is None:
        fetched = fetch_lyrics(track)
        if not fetched:
            raise HTTPException(status_code=404, detail="Lyrics not found")
        save_lyrics(
            key,
            fetched.get("provider") or "lrclib",
            fetched.get("synced_lrc"),
            fetched.get("plain"),
            fetched.get("instrumental", False),
            fetched.get("has_word_sync", False),
            fetched.get("source_url"),
        )
        cached = get_lyrics(key)
        if cached is None:
            raise HTTPException(status_code=404, detail="Lyrics not found")

    return _lyrics_payload(key, cached)


@app.get("/api/tracks/{track_key:path}")
def track_detail(track_key: str):
    lookup = _track_aliases(_library_tracks())
    track = lookup.get(track_key)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    return _track_detail_payload(track)


@app.get("/api/artists/{artist_id:path}")
def artist_detail(artist_id: str):
    raw_id = artist_id.strip()
    if not raw_id:
        raise HTTPException(status_code=400, detail="artist_id must not be empty.")

    resolved = resolve_artist_id(raw_id)
    payload = None
    if resolved:
        try:
            enrich_artist(resolved)
        except Exception as error:
            logger.warning("Artist enrichment failed for %s: %s", resolved, error)
        payload = artist_payload(resolved)

    name = (payload or {}).get("name") or raw_id
    albums = _artist_albums(name)

    if not payload and not albums:
        raise HTTPException(status_code=404, detail="Artist not found")

    if not payload:
        payload = {
            "artist_id": resolved or raw_id,
            "name": name,
            "bio": "",
            "image_url": "",
            "country": "",
            "area": "",
            "genres": [],
            "similar_artists": [],
        }

    return {
        **payload,
        "albums": albums,
        "lastfm_configured": bool(LASTFM_API_KEY),
    }


@app.post("/api/enrich", status_code=202)
def enrich(payload: EnrichRequest):
    track_key = payload.track_key.strip()
    artist_id = payload.artist_id.strip()
    album_id = payload.album_id.strip()

    if track_key:
        return _start_enrich("track", track_key, force=payload.force)
    if artist_id:
        return _start_enrich("artist", artist_id, force=payload.force)
    if album_id:
        return _start_enrich("album", album_id, force=payload.force)
    return _start_enrich("backfill", "", force=payload.force)


@app.get("/api/enrich/status")
def enrichment_status():
    return _enrich_snapshot()


@app.get("/api/stream/{relpath:path}")
def stream(relpath: str):
    path = _media_path(LIBRARY_ROOT, relpath)

    if path is None or path.suffix.lower() != ".mp3" or not path.is_file():
        raise HTTPException(status_code=404, detail="Track not found")

    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/cover")
def cover(track: str = ""):
    path = _media_path(LIBRARY_ROOT, track)

    if path is None:
        raise HTTPException(status_code=404, detail="Cover not found")

    try:
        mtime = path.stat().st_mtime
    except OSError:
        raise HTTPException(status_code=404, detail="Cover not found")

    picture = _read_cover(str(path), mtime)

    if not picture:
        raise HTTPException(status_code=404, detail="Cover not found")

    data, mime = picture
    return Response(
        content=data,
        media_type=mime,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.post("/api/search")
def search(payload: SearchRequest, background_tasks: BackgroundTasks):
    global _job_counter

    target = payload.target.strip()

    if not target:
        raise HTTPException(
            status_code=400,
            detail="target must not be empty.",
        )

    cached = get_cached_artist(target)
    if cached:
        logger.info("Returning cached data for %s", target)
        return cached

    with _job_lock:
        existing = _find_search_job(target)
        if existing:
            return JSONResponse(
                status_code=202,
                content={
                    "job": _job_json(existing, include_log=False),
                    "queued": True,
                },
            )

        _job_counter += 1
        job = {
            "id": _job_counter,
            "mode": "search",
            "target": target,
            "state": "queued",
            "created": time.time(),
            "started": None,
            "finished": None,
            "result": None,
            "error": None,
            "_log": JobLog(),
            "tracks": [],
        }
        _jobs[job["id"]] = job

        if len(_jobs) > 50:
            for old_id in sorted(_jobs)[:-50]:
                _jobs.pop(old_id, None)

    background_tasks.add_task(_enqueue_search_job, job["id"])

    return JSONResponse(
        status_code=202,
        content={"job": _job_json(job, include_log=False), "queued": True},
    )


@app.post("/api/download", status_code=202)
def download(payload: DownloadRequest, background_tasks: BackgroundTasks):
    global _job_counter

    mode = payload.mode.strip().lower()
    target = payload.target.strip()

    if mode not in ("artist", "url", "selection"):
        raise HTTPException(
            status_code=400,
            detail="mode must be 'artist', 'url' or 'selection'.",
        )

    tracks = []

    if mode == "selection":
        if not payload.tracks:
            raise HTTPException(
                status_code=400,
                detail="tracks must not be empty.",
            )

        for track in payload.tracks:
            title = track.title.strip()
            artist = track.artist.strip()

            if not title or not artist:
                raise HTTPException(
                    status_code=400,
                    detail="every track needs a title and an artist.",
                )

            tracks.append({
                "title": title,
                "album": track.album.strip(),
                "artist": artist,
            })

        target = target or (
            "1 track" if len(tracks) == 1 else f"{len(tracks)} tracks"
        )
    else:
        if not target:
            raise HTTPException(
                status_code=400,
                detail="target must not be empty.",
            )

        if mode == "url" and not target.startswith(("http://", "https://")):
            raise HTTPException(
                status_code=400,
                detail="target must start with http:// or https://.",
            )

    with _job_lock:
        _job_counter += 1
        job = {
            "id": _job_counter,
            "mode": mode,
            "target": target,
            "state": "queued",
            "created": time.time(),
            "started": None,
            "finished": None,
            "result": None,
            "error": None,
            "_log": JobLog(),
            "tracks": tracks,
        }
        _jobs[job["id"]] = job

        if len(_jobs) > 50:
            for old_id in sorted(_jobs)[:-50]:
                _jobs.pop(old_id, None)

    background_tasks.add_task(_enqueue_job, job["id"])

    return {"job": _job_json(job, include_log=False)}


@app.get("/api/jobs")
def jobs():
    with _job_lock:
        items = sorted(_jobs.values(), key=lambda job: job["id"], reverse=True)[:20]
        return {"jobs": [_job_json(job) for job in items]}


@app.get("/api/notifications")
def notifications():
    return {
        "notifications": list_notifications(50),
        "unread": unread_count(),
    }


@app.post("/api/notifications/read-all")
def notifications_read_all():
    updated = mark_all_notifications_read()
    return {"updated": updated, "unread": 0}


@app.post("/api/notifications/{notification_id}/read")
def notification_read(notification_id: int):
    mark_notification_read(notification_id)
    return {"id": notification_id, "read": True, "unread": unread_count()}


def parse_args():
    parser = argparse.ArgumentParser(description="Run the yt-music-downloader REST API.")
    parser.add_argument("--host", default=SERVER_HOST, help="Bind address (default: %(default)s)")
    parser.add_argument("--port", type=int, default=SERVER_PORT, help="Port (default: %(default)s)")
    parser.add_argument(
        "-o", "--downloads", default=None,
        help=f"Staging directory, overriding config (default: {STAGING_DIR})",
    )
    parser.add_argument("--reload", action="store_true", help="Reload on code changes (development)")
    return parser.parse_args()


def main():
    setup_logging()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    if args.downloads:
        configure_library(args.downloads)

    logger.info(
        f"yt-music-downloader API: http://{args.host}:{args.port}  "
        f"(staging: {STAGING_ROOT}, library: {LIBRARY_ROOT})"
    )

    if args.reload:
        uvicorn.run(
            "server:app",
            host=args.host,
            port=args.port,
            reload=True,
            app_dir=str(API_DIR),
            access_log=False,
        )
    else:
        uvicorn.run(app, host=args.host, port=args.port, access_log=False)


if __name__ == "__main__":
    main()
