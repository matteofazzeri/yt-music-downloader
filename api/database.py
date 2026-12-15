"""SQLite cache for artist previews and download state."""

import sqlite3
import threading
import time
from pathlib import Path

from logger import get_logger

logger = get_logger(__name__)

DB_PATH = Path(__file__).resolve().parent.parent / "library.db"
_lock = threading.Lock()


def get_connection():
    """Open a connection usable from any thread."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the schema if it does not exist."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS artists (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    last_checked INTEGER NOT NULL,
                    check_interval INTEGER DEFAULT 1,
                    image_url TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS albums (
                    id TEXT PRIMARY KEY,
                    artist_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    type TEXT NOT NULL,
                    year TEXT,
                    cover_url TEXT,
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (artist_id) REFERENCES artists (id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tracks (
                    id TEXT PRIMARY KEY,
                    album_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    duration INTEGER NOT NULL,
                    file_path TEXT,
                    is_downloaded INTEGER DEFAULT 0,
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (album_id) REFERENCES albums (id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS favorites (
                    track_id TEXT PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_albums_artist ON albums (artist_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks (album_id)")
            conn.commit()
            logger.info("Database initialized at %s", DB_PATH)
        finally:
            conn.close()


def get_cached_artist(artist_name):
    """Return the cached preview for an artist, or None."""
    conn = get_connection()
    try:
        artist = conn.execute(
            "SELECT id, name FROM artists WHERE name = ? COLLATE NOCASE",
            (artist_name,),
        ).fetchone()

        if not artist:
            return None

        albums = conn.execute(
            """SELECT id, title, type, year, cover_url FROM albums
               WHERE artist_id = ? ORDER BY position, rowid""",
            (artist["id"],),
        ).fetchall()

        releases = []

        for album in albums:
            tracks = conn.execute(
                """SELECT id, title, duration, is_downloaded FROM tracks
                   WHERE album_id = ? ORDER BY position, rowid""",
                (album["id"],),
            ).fetchall()

            if not tracks:
                continue

            releases.append({
                "id": album["id"],
                "title": album["title"],
                "type": album["type"],
                "year": album["year"] or "",
                "cover_url": album["cover_url"] or "",
                "tracks": [
                    {
                        "id": track["id"],
                        "title": track["title"],
                        "duration": track["duration"],
                        "is_downloaded": bool(track["is_downloaded"]),
                    }
                    for track in tracks
                ],
            })

        if not releases:
            return None

        return {"id": artist["id"], "artist": artist["name"], "releases": releases}
    finally:
        conn.close()


def get_album_metadata():
    """Return album metadata keyed by (artist, title), case-insensitive."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT artists.name AS artist, albums.id, albums.title, albums.type,
                      albums.year, albums.cover_url
               FROM albums JOIN artists ON albums.artist_id = artists.id"""
        ).fetchall()
    finally:
        conn.close()

    return {
        (row["artist"].casefold(), row["title"].casefold()): {
            "id": row["id"],
            "type": row["type"],
            "year": row["year"] or "",
            "cover_url": row["cover_url"] or "",
        }
        for row in rows
    }


def add_favorite(track_id):
    """Mark a track as favorite (idempotent)."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO favorites (track_id, created_at) VALUES (?, ?)",
                (track_id, int(time.time())),
            )
            conn.commit()
        finally:
            conn.close()


def remove_favorite(track_id):
    """Remove a track from favorites (idempotent)."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute("DELETE FROM favorites WHERE track_id = ?", (track_id,))
            conn.commit()
        finally:
            conn.close()


def get_favorites():
    """Return favorite track IDs, newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT track_id FROM favorites ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    finally:
        conn.close()
    return [row["track_id"] for row in rows]


def is_favorite(track_id):
    """Return whether a track is a favorite."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM favorites WHERE track_id = ?", (track_id,)
        ).fetchone()
    finally:
        conn.close()
    return row is not None


def save_artist_to_db(preview_data):
    """Persist a preview_artist() response, preserving existing download state."""
    artist_name = preview_data.get("artist")
    releases = preview_data.get("releases", [])

    if not artist_name or not releases:
        return

    artist_id = preview_data.get("id") or artist_name

    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO artists (id, name, last_checked, check_interval)
                   VALUES (?, ?, ?, 1)
                   ON CONFLICT(id) DO UPDATE SET
                       name = excluded.name,
                       last_checked = excluded.last_checked""",
                (artist_id, artist_name, int(time.time())),
            )

            for album_position, release in enumerate(releases, 1):
                album_id = release.get("id") or f"{artist_id}:{release['title']}"
                conn.execute(
                    """INSERT INTO albums (id, artist_id, title, type, year, cover_url, position)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET
                           artist_id = excluded.artist_id,
                           title = excluded.title,
                           type = excluded.type,
                           year = excluded.year,
                           cover_url = excluded.cover_url,
                           position = excluded.position""",
                    (
                        album_id,
                        artist_id,
                        release["title"],
                        release["type"],
                        release.get("year", ""),
                        release.get("cover_url", ""),
                        album_position,
                    ),
                )

                for track_position, track in enumerate(release.get("tracks", []), 1):
                    track_id = track.get("id") or f"{album_id}:{track['title']}"
                    conn.execute(
                        """INSERT INTO tracks (id, album_id, title, duration, position)
                           VALUES (?, ?, ?, ?, ?)
                           ON CONFLICT(id) DO UPDATE SET
                               album_id = excluded.album_id,
                               title = excluded.title,
                               duration = excluded.duration,
                               position = excluded.position""",
                        (
                            track_id,
                            album_id,
                            track["title"],
                            track["duration"],
                            track_position,
                        ),
                    )

            conn.commit()
            logger.info("Cached %s with %d releases", artist_name, len(releases))
        except Exception as e:
            conn.rollback()
            logger.error("Failed to cache artist %s: %s", artist_name, e)
        finally:
            conn.close()


def mark_track_downloaded(artist_name, album_title, track_title, file_path):
    """Store the file path of a downloaded track, if the artist is cached."""
    with _lock:
        conn = get_connection()
        try:
            row = conn.execute(
                """SELECT tracks.id FROM tracks
                   JOIN albums ON tracks.album_id = albums.id
                   JOIN artists ON albums.artist_id = artists.id
                   WHERE artists.name = ? COLLATE NOCASE
                     AND albums.title = ? COLLATE NOCASE
                     AND tracks.title = ? COLLATE NOCASE""",
                (artist_name, album_title, track_title),
            ).fetchone()

            if not row:
                return

            conn.execute(
                "UPDATE tracks SET is_downloaded = 1, file_path = ? WHERE id = ?",
                (file_path, row["id"]),
            )
            conn.commit()
        except sqlite3.OperationalError as e:
            # No database yet (CLI-only run): nothing to track.
            logger.debug("Download not recorded in database: %s", e)
        finally:
            conn.close()


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        DB_PATH = Path(tmp) / "test.db"
        init_db()

        sample = {
            "id": "artist-mbid",
            "artist": "Madvillain",
            "releases": [
                {
                    "id": "rg-1",
                    "title": "Madvillainy",
                    "type": "Album",
                    "year": "2004",
                    "cover_url": "https://coverartarchive.org/release-group/rg-1/front-500",
                    "tracks": [
                        {"id": "track-1", "title": "Accordion", "duration": 200, "is_downloaded": False},
                        {"id": "track-2", "title": "Meat Grinder", "duration": 180, "is_downloaded": False},
                    ],
                },
                {
                    "id": "rg-2",
                    "title": "All Caps",
                    "type": "Single",
                    "year": "2004",
                    "cover_url": "https://coverartarchive.org/release-group/rg-2/front-500",
                    "tracks": [
                        {"id": "track-3", "title": "All Caps", "duration": 150, "is_downloaded": False},
                    ],
                },
            ],
        }

        save_artist_to_db(sample)
        assert get_cached_artist("madvillain") == sample

        meta = get_album_metadata()
        assert meta[("madvillain", "madvillainy")] == {
            "id": "rg-1",
            "type": "Album",
            "year": "2004",
            "cover_url": "https://coverartarchive.org/release-group/rg-1/front-500",
        }

        mark_track_downloaded("Madvillain", "Madvillainy", "Meat Grinder", "/tmp/x.mp3")
        save_artist_to_db(sample)  # re-caching must keep download state

        conn = get_connection()
        row = conn.execute(
            "SELECT is_downloaded, file_path FROM tracks WHERE id = 'track-2'"
        ).fetchone()
        conn.close()
        assert row["is_downloaded"] == 1 and row["file_path"] == "/tmp/x.mp3"

        assert get_favorites() == [] and not is_favorite("track-1")
        add_favorite("track-1")
        add_favorite("track-1")  # idempotent
        assert get_favorites() == ["track-1"] and is_favorite("track-1")
        remove_favorite("track-1")
        assert get_favorites() == [] and not is_favorite("track-1")

        print("database self-check OK")
