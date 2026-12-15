"""LinkThatArtist REST API."""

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
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from database import (
    add_favorite,
    get_album_metadata,
    get_cached_artist,
    get_favorites,
    init_db,
    remove_favorite,
    save_artist_to_db,
)
from library import JobLog, _media_path, _read_cover, scan_library
from logger import get_logger, setup_logging

API_DIR = Path(__file__).resolve().parent

logger = get_logger(__name__)


def default_downloads():
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.expanduser("~"), "Music", "LinkThatArtist")
    return "downloads"


DOWNLOAD_ROOT = Path(
    os.environ.get("LTA_DOWNLOAD_ROOT", default_downloads())
).expanduser().resolve()

DEFAULT_CORS_ORIGINS = ",".join((
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("LTA_CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(app):
    DOWNLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="LinkThatArtist API",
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


_jobs = {}
_job_queue = queue.Queue()
_job_lock = threading.Lock()
_job_counter = 0
_worker_started = False


def configure_library(path):
    global DOWNLOAD_ROOT

    DOWNLOAD_ROOT = Path(path).expanduser().resolve()
    os.environ["LTA_DOWNLOAD_ROOT"] = str(DOWNLOAD_ROOT)
    DOWNLOAD_ROOT.mkdir(parents=True, exist_ok=True)


def _job_json(job, include_log=True):
    data = {
        "id": job["id"],
        "mode": job["mode"],
        "target": job["target"],
        "state": job["state"],
        "created": job["created"],
        "started": job["started"],
        "finished": job["finished"],
    }

    if include_log:
        data["log"] = job["_log"].getvalue()[-6000:]

    return data


def _run_download(mode, target, root, tracks=None):
    from main import download_artist, download_from_url, download_selection

    if mode == "artist":
        download_artist(target, root)
    elif mode == "selection":
        download_selection(tracks or [], root)
    else:
        download_from_url(target, root)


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
                        str(DOWNLOAD_ROOT),
                        job.get("tracks"),
                    )
                state = "done"
            except Exception:
                job["_log"].write(traceback.format_exc())
            finally:
                with _job_lock:
                    job["state"] = state
                    job["finished"] = time.time()
        finally:
            _job_queue.task_done()


def _ensure_worker():
    global _worker_started

    with _job_lock:
        if _worker_started:
            return
        _worker_started = True

    threading.Thread(target=_worker_loop, name="download-worker", daemon=True).start()


def _enqueue_job(job_id):
    _ensure_worker()
    _job_queue.put(job_id)


@app.get("/api/library")
def library():
    tracks = scan_library(str(DOWNLOAD_ROOT))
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
        track["favorited"] = track["id"] in favorites
        track["stream"] = "/api/stream/" + quote(track["id"])
        track["cover"] = (
            "/api/cover?track=" + quote(track["id"])
            if track["has_cover"] else None
        )

    return {
        "tracks": tracks,
        "count": len(tracks),
        "root": str(DOWNLOAD_ROOT),
    }


@app.get("/api/favorites")
def favorites():
    ids = get_favorites()
    return {"favorites": ids, "count": len(ids)}


@app.post("/api/favorites/{track_id:path}")
def favorite(track_id: str):
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    add_favorite(track_id)
    return {"track_id": track_id, "favorited": True}


@app.delete("/api/favorites/{track_id:path}")
def unfavorite(track_id: str):
    if not track_id.strip():
        raise HTTPException(status_code=400, detail="track_id must not be empty.")

    remove_favorite(track_id)
    return {"track_id": track_id, "favorited": False}


@app.get("/api/stream/{relpath:path}")
def stream(relpath: str):
    path = _media_path(DOWNLOAD_ROOT, relpath)

    if path is None or path.suffix.lower() != ".mp3" or not path.is_file():
        raise HTTPException(status_code=404, detail="Track not found")

    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/cover")
def cover(track: str = ""):
    path = _media_path(DOWNLOAD_ROOT, track)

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
def search(payload: SearchRequest):
    target = payload.target.strip()

    if not target:
        raise HTTPException(
            status_code=400,
            detail="target must not be empty.",
        )

    from music import preview_artist

    cached = get_cached_artist(target)
    if cached:
        logger.info("Returning cached data for %s", target)
        return cached

    try:
        data = preview_artist(target)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))

    save_artist_to_db(data)
    return data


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


def parse_args():
    parser = argparse.ArgumentParser(description="Run the LinkThatArtist REST API.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    parser.add_argument("-o", "--downloads", default=default_downloads(), help="Library directory")
    parser.add_argument("--reload", action="store_true", help="Reload on code changes (development)")
    return parser.parse_args()


def main():
    setup_logging()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    configure_library(args.downloads)

    logger.info(
        f"LinkThatArtist API: http://{args.host}:{args.port}  (library: {DOWNLOAD_ROOT})"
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
