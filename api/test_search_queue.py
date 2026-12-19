"""API self-check for the background search queue and notifications.

Runs FastAPI + uvicorn on a temporary DB/library with preview_artist and the
download worker mocked. No MusicBrainz, YouTube, or real library access.
"""

import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

API_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(API_DIR))

_tmp = tempfile.TemporaryDirectory()
_root = Path(_tmp.name)
os.environ["LTA_STAGING_DIR"] = str(_root / "staging")
os.environ["LTA_LIBRARY_DIR"] = str(_root / "library")
os.environ["LTA_DB_PATH"] = str(_root / "library.db")
os.environ["LTA_LOGS_DIR"] = str(_root / "logs")

import music  # noqa: E402
import server  # noqa: E402
import uvicorn  # noqa: E402


def sample_preview(artist, artist_id):
    return {
        "id": artist_id,
        "artist": artist,
        "releases": [
            {
                "id": f"{artist_id}-rg-1",
                "title": "Album One",
                "type": "Album",
                "year": "2004",
                "cover_url": "https://example.invalid/cover-1.jpg",
                "tracks": [
                    {
                        "id": f"{artist_id}-t-1",
                        "title": "Track One",
                        "duration": 200,
                        "is_downloaded": False,
                    },
                    {
                        "id": f"{artist_id}-t-2",
                        "title": "Track Two",
                        "duration": 180,
                        "is_downloaded": False,
                    },
                ],
            },
            {
                "id": f"{artist_id}-rg-2",
                "title": "Single One",
                "type": "Single",
                "year": "2004",
                "cover_url": "https://example.invalid/cover-2.jpg",
                "tracks": [
                    {
                        "id": f"{artist_id}-t-3",
                        "title": "B-Side",
                        "duration": 150,
                        "is_downloaded": False,
                    }
                ],
            },
        ],
    }


slow_started = threading.Event()
slow_gate = threading.Event()


def fake_preview_artist(target):
    name = target.strip()
    folded = name.casefold()
    if folded == "slow artist":
        slow_started.set()
        slow_gate.wait(5)
        return sample_preview("Slow Artist", "slow-artist")
    if "missing" in folded:
        raise LookupError(f"No MusicBrainz artist matched {name!r}")
    return sample_preview("Madvillain", "madvillain")


def fake_run_download(mode, target, staging_root, library_root, tracks=None):
    if "fail" in target.casefold():
        raise RuntimeError("simulated download failure")


music.preview_artist = fake_preview_artist
server._run_download = fake_run_download


def pick_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


port = pick_port()
base_url = f"http://127.0.0.1:{port}"


def call(method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base_url + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw) if raw else {}


def get_jobs():
    status, body = call("GET", "/api/jobs")
    assert status == 200, (status, body)
    return body["jobs"]


def wait_job(job_id, timeout=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = next((item for item in get_jobs() if item["id"] == job_id), None)
        if job and job["state"] in ("done", "error"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


def wait_started(timeout=5):
    assert slow_started.wait(timeout), "slow search never started"


def notifications():
    status, body = call("GET", "/api/notifications")
    assert status == 200, (status, body)
    return body


def find_notification(items, notification_type, job_id=None):
    return next(
        (
            item
            for item in items
            if item["type"] == notification_type
            and (job_id is None or item["job_id"] == job_id)
        ),
        None,
    )


uvicorn_config = uvicorn.Config(
    server.app,
    host="127.0.0.1",
    port=port,
    log_level="warning",
    access_log=False,
)
uvicorn_server = uvicorn.Server(uvicorn_config)
server_thread = threading.Thread(target=uvicorn_server.run, daemon=True)
server_thread.start()

try:
    deadline = time.time() + 5
    while not uvicorn_server.started:
        assert time.time() < deadline, "uvicorn did not start"
        time.sleep(0.02)

    status, body = call("POST", "/api/search", {"target": "   "})
    assert status == 400, (status, body)

    # Background search: 202 -> done -> cached 200 + notification.
    status, body = call("POST", "/api/search", {"target": "Madvillain"})
    assert status == 202, (status, body)
    assert body["queued"] is True
    search_job = body["job"]
    assert search_job["mode"] == "search"
    assert search_job["target"] == "Madvillain"
    assert search_job["state"] in ("queued", "running")
    done = wait_job(search_job["id"])
    assert done["state"] == "done", done
    assert done["error"] is None
    assert done["result"] == {
        "artist": "Madvillain",
        "releases": 2,
        "tracks": 3,
    }, done
    assert "Searching MusicBrainz" in done["log"]
    assert "Found 2 releases (3 tracks)" in done["log"]

    status, cached = call("POST", "/api/search", {"target": "madvillain"})
    assert status == 200, (status, cached)
    assert cached == sample_preview("Madvillain", "madvillain")

    payload = notifications()
    note = find_notification(payload["notifications"], "search_done", search_job["id"])
    assert note is not None, payload
    assert note["title"] == "Search ready: Madvillain"
    assert note["body"] == "2 releases · 3 tracks"
    assert note["artist"] == "Madvillain"
    assert note["read_at"] is None

    # Dedupe a queued/running search case-insensitively.
    status, body = call("POST", "/api/search", {"target": "Slow Artist"})
    assert status == 202, (status, body)
    slow_job = body["job"]
    wait_started()
    status, duplicate = call("POST", "/api/search", {"target": "slow artist"})
    assert status == 202, (status, duplicate)
    assert duplicate["queued"] is True
    assert duplicate["job"]["id"] == slow_job["id"], (slow_job, duplicate)
    slow_gate.set()
    slow_done = wait_job(slow_job["id"])
    assert slow_done["state"] == "done"
    assert slow_done["result"]["artist"] == "Slow Artist"
    slow_jobs = [
        item
        for item in get_jobs()
        if item["mode"] == "search" and item["target"].casefold() == "slow artist"
    ]
    assert len(slow_jobs) == 1, slow_jobs

    # LookupError -> error job + search_error notification.
    status, body = call("POST", "/api/search", {"target": "Missing Artist"})
    assert status == 202, (status, body)
    missing_job = body["job"]
    missing_done = wait_job(missing_job["id"])
    assert missing_done["state"] == "error"
    assert missing_done["error"] == "Artist not found"
    assert missing_done["result"] is None

    payload = notifications()
    missing_note = find_notification(
        payload["notifications"], "search_error", missing_job["id"]
    )
    assert missing_note is not None, payload
    assert missing_note["title"] == "Search failed: Missing Artist"
    assert missing_note["body"] == "Artist not found"
    assert missing_note["artist"] == "Missing Artist"
    assert payload["unread"] == 3

    # Download worker notifications.
    status, body = call(
        "POST", "/api/download", {"mode": "artist", "target": "Notify Artist"}
    )
    assert status == 202, (status, body)
    download_job = body["job"]
    download_done = wait_job(download_job["id"])
    assert download_done["state"] == "done", download_done

    status, body = call(
        "POST", "/api/download", {"mode": "artist", "target": "Fail Artist"}
    )
    assert status == 202, (status, body)
    failed_download = body["job"]
    failed_done = wait_job(failed_download["id"])
    assert failed_done["state"] == "error", failed_done

    payload = notifications()
    assert payload["unread"] == 5
    done_note = find_notification(
        payload["notifications"], "download_done", download_job["id"]
    )
    assert done_note is not None, payload
    assert done_note["title"] == "Download complete"
    assert done_note["body"] == "Notify Artist"
    failed_note = find_notification(
        payload["notifications"], "download_error", failed_download["id"]
    )
    assert failed_note is not None, payload
    assert failed_note["title"] == "Download failed"
    assert failed_note["body"] == "Fail Artist"

    ids = [item["id"] for item in payload["notifications"]]
    assert ids == sorted(ids, reverse=True)
    assert len(payload["notifications"]) == 5

    status, body = call("POST", f"/api/notifications/{note['id']}/read")
    assert status == 200, (status, body)
    assert body["unread"] == 4
    status, body = call("POST", f"/api/notifications/{note['id']}/read")
    assert status == 200 and body["unread"] == 4, (status, body)

    status, body = call("POST", "/api/notifications/read-all")
    assert status == 200, (status, body)
    assert body["unread"] == 0
    payload = notifications()
    assert payload["unread"] == 0
    assert all(item["read_at"] is not None for item in payload["notifications"])

    print("search queue API check OK")
finally:
    uvicorn_server.should_exit = True
    server_thread.join(timeout=5)
    _tmp.cleanup()
