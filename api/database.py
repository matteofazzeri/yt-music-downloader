"""SQLite cache for artist previews and download state."""

import sqlite3
import threading
import time
from pathlib import Path

from config import DB_PATH
from logger import get_logger

logger = get_logger(__name__)

_lock = threading.Lock()


def get_connection():
    """Open a connection usable from any thread."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS playlists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS playlist_tracks (
                    playlist_id INTEGER NOT NULL,
                    track_id TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    PRIMARY KEY (playlist_id, track_id),
                    FOREIGN KEY (playlist_id) REFERENCES playlists (id) ON DELETE CASCADE
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS lyrics (
                    track_key TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    synced_lrc TEXT,
                    plain TEXT,
                    instrumental INTEGER DEFAULT 0,
                    has_word_sync INTEGER DEFAULT 0,
                    fetched_at INTEGER NOT NULL,
                    source_url TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_albums_artist ON albums (artist_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks (album_id)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_playlist_tracks_position "
                "ON playlist_tracks (playlist_id, position)"
            )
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


def get_track_metadata():
    """Return cached MusicBrainz track metadata keyed by (artist, album, title)."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT artists.name AS artist, albums.title AS album,
                      tracks.id, tracks.title, tracks.duration
               FROM tracks
               JOIN albums ON tracks.album_id = albums.id
               JOIN artists ON albums.artist_id = artists.id
               ORDER BY tracks.rowid"""
        ).fetchall()
    finally:
        conn.close()

    result = {}

    for row in rows:
        key = (
            row["artist"].casefold(),
            row["album"].casefold(),
            row["title"].casefold(),
        )
        result.setdefault(key, {"id": row["id"], "duration": row["duration"]})

    return result


def get_lyrics(track_key):
    """Return cached lyrics for a canonical track key, or None."""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT track_key, provider, synced_lrc, plain, instrumental,
                      has_word_sync, fetched_at, source_url
               FROM lyrics WHERE track_key = ?""",
            (track_key,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "track_key": row["track_key"],
        "provider": row["provider"],
        "synced_lrc": row["synced_lrc"],
        "plain": row["plain"],
        "instrumental": bool(row["instrumental"]),
        "has_word_sync": bool(row["has_word_sync"]),
        "fetched_at": row["fetched_at"],
        "source_url": row["source_url"],
    }


def save_lyrics(
    track_key,
    provider,
    synced_lrc=None,
    plain=None,
    instrumental=False,
    has_word_sync=False,
    source_url=None,
):
    """Insert or replace cached lyrics for a canonical track key."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO lyrics (
                       track_key, provider, synced_lrc, plain, instrumental,
                       has_word_sync, fetched_at, source_url
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(track_key) DO UPDATE SET
                       provider = excluded.provider,
                       synced_lrc = excluded.synced_lrc,
                       plain = excluded.plain,
                       instrumental = excluded.instrumental,
                       has_word_sync = excluded.has_word_sync,
                       fetched_at = excluded.fetched_at,
                       source_url = excluded.source_url""",
                (
                    track_key,
                    provider,
                    synced_lrc,
                    plain,
                    int(bool(instrumental)),
                    int(bool(has_word_sync)),
                    int(time.time()),
                    source_url,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return get_lyrics(track_key)


def migrate_track_ids(mapping):
    """Rewrite legacy track IDs in favorites/playlists to canonical keys."""
    mapping = {
        old: new
        for old, new in mapping.items()
        if old and new and old != new
    }
    if not mapping:
        return 0

    changed = 0

    with _lock:
        conn = get_connection()
        try:
            for old, new in mapping.items():
                favorites = conn.execute(
                    "SELECT created_at FROM favorites WHERE track_id = ?",
                    (old,),
                ).fetchall()
                for row in favorites:
                    conn.execute(
                        """INSERT OR IGNORE INTO favorites (track_id, created_at)
                           VALUES (?, ?)""",
                        (new, row["created_at"]),
                    )
                    conn.execute(
                        "DELETE FROM favorites WHERE track_id = ?", (old,)
                    )
                    changed += 1

                playlist_rows = conn.execute(
                    """SELECT playlist_id FROM playlist_tracks
                       WHERE track_id = ? ORDER BY playlist_id, position""",
                    (old,),
                ).fetchall()
                affected = []
                for row in playlist_rows:
                    playlist_id = row["playlist_id"]
                    if playlist_id not in affected:
                        affected.append(playlist_id)

                    duplicate = conn.execute(
                        """SELECT 1 FROM playlist_tracks
                           WHERE playlist_id = ? AND track_id = ?""",
                        (playlist_id, new),
                    ).fetchone()
                    if duplicate:
                        conn.execute(
                            """DELETE FROM playlist_tracks
                               WHERE playlist_id = ? AND track_id = ?""",
                            (playlist_id, old),
                        )
                    else:
                        conn.execute(
                            """UPDATE playlist_tracks SET track_id = ?
                               WHERE playlist_id = ? AND track_id = ?""",
                            (new, playlist_id, old),
                        )
                    changed += 1

                for playlist_id in affected:
                    ordered = conn.execute(
                        """SELECT track_id FROM playlist_tracks
                           WHERE playlist_id = ? ORDER BY position, rowid""",
                        (playlist_id,),
                    ).fetchall()
                    for position, row in enumerate(ordered):
                        conn.execute(
                            """UPDATE playlist_tracks SET position = ?
                               WHERE playlist_id = ? AND track_id = ?""",
                            (position, playlist_id, row["track_id"]),
                        )

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return changed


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


def list_playlists():
    """Return all playlists with track counts."""
    with _lock:
        conn = get_connection()
        try:
            rows = conn.execute(
                """SELECT playlists.id, playlists.name,
                          COUNT(playlist_tracks.track_id) AS track_count
                   FROM playlists
                   LEFT JOIN playlist_tracks ON playlist_tracks.playlist_id = playlists.id
                   GROUP BY playlists.id
                   ORDER BY playlists.id"""
            ).fetchall()
        finally:
            conn.close()

    return [
        {"id": row["id"], "name": row["name"], "track_count": row["track_count"]}
        for row in rows
    ]


def create_playlist(name):
    """Create a playlist and return its summary."""
    now = int(time.time())

    with _lock:
        conn = get_connection()
        try:
            cursor = conn.execute(
                "INSERT INTO playlists (name, created_at) VALUES (?, ?)",
                (name, now),
            )
            conn.commit()
            playlist_id = cursor.lastrowid
        finally:
            conn.close()

    logger.info("Created playlist %s (%s)", name, playlist_id)
    return {"id": playlist_id, "name": name, "track_count": 0}


def rename_playlist(playlist_id, name):
    """Rename a playlist, returning its summary or None when missing."""
    with _lock:
        conn = get_connection()
        try:
            exists = conn.execute(
                "SELECT 1 FROM playlists WHERE id = ?", (playlist_id,)
            ).fetchone()
            if not exists:
                return None

            conn.execute(
                "UPDATE playlists SET name = ? WHERE id = ?", (name, playlist_id)
            )
            track_count = conn.execute(
                "SELECT COUNT(*) FROM playlist_tracks WHERE playlist_id = ?",
                (playlist_id,),
            ).fetchone()[0]
            conn.commit()
        finally:
            conn.close()

    return {"id": playlist_id, "name": name, "track_count": track_count}


def delete_playlist(playlist_id):
    """Delete a playlist and its tracks; return whether it existed."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                "DELETE FROM playlist_tracks WHERE playlist_id = ?", (playlist_id,)
            )
            deleted = (
                conn.execute(
                    "DELETE FROM playlists WHERE id = ?", (playlist_id,)
                ).rowcount
                > 0
            )
            conn.commit()
        finally:
            conn.close()

    return deleted


def get_playlist(playlist_id):
    """Return a playlist with ordered track IDs, or None."""
    with _lock:
        conn = get_connection()
        try:
            playlist = conn.execute(
                "SELECT id, name FROM playlists WHERE id = ?", (playlist_id,)
            ).fetchone()
            if not playlist:
                return None

            tracks = conn.execute(
                """SELECT track_id FROM playlist_tracks
                   WHERE playlist_id = ? ORDER BY position, rowid""",
                (playlist_id,),
            ).fetchall()
        finally:
            conn.close()

    return {
        "id": playlist["id"],
        "name": playlist["name"],
        "track_ids": [track["track_id"] for track in tracks],
    }


def add_track_to_playlist(playlist_id, track_id):
    """Append a track; return True if added, False if present, None if missing."""
    with _lock:
        conn = get_connection()
        try:
            exists = conn.execute(
                "SELECT 1 FROM playlists WHERE id = ?", (playlist_id,)
            ).fetchone()
            if not exists:
                return None

            present = conn.execute(
                """SELECT 1 FROM playlist_tracks
                   WHERE playlist_id = ? AND track_id = ?""",
                (playlist_id, track_id),
            ).fetchone()
            if present:
                return False

            position = conn.execute(
                """SELECT COALESCE(MAX(position) + 1, 0)
                   FROM playlist_tracks WHERE playlist_id = ?""",
                (playlist_id,),
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO playlist_tracks (playlist_id, track_id, position)
                   VALUES (?, ?, ?)""",
                (playlist_id, track_id, position),
            )
            conn.commit()
        finally:
            conn.close()

    return True


def remove_track_from_playlist(playlist_id, track_id):
    """Remove a track and compact positions; None if the playlist is missing."""
    with _lock:
        conn = get_connection()
        try:
            exists = conn.execute(
                "SELECT 1 FROM playlists WHERE id = ?", (playlist_id,)
            ).fetchone()
            if not exists:
                return None

            removed = (
                conn.execute(
                    """DELETE FROM playlist_tracks
                       WHERE playlist_id = ? AND track_id = ?""",
                    (playlist_id, track_id),
                ).rowcount
                > 0
            )

            if removed:
                rows = conn.execute(
                    """SELECT track_id FROM playlist_tracks
                       WHERE playlist_id = ? ORDER BY position, rowid""",
                    (playlist_id,),
                ).fetchall()
                for position, row in enumerate(rows):
                    conn.execute(
                        """UPDATE playlist_tracks SET position = ?
                           WHERE playlist_id = ? AND track_id = ?""",
                        (position, playlist_id, row["track_id"]),
                    )
                conn.commit()
        finally:
            conn.close()

    return removed


def reorder_playlist(playlist_id, track_ids):
    """Replace playlist order; require the exact same track IDs."""
    with _lock:
        conn = get_connection()
        try:
            exists = conn.execute(
                "SELECT 1 FROM playlists WHERE id = ?", (playlist_id,)
            ).fetchone()
            if not exists:
                return None

            rows = conn.execute(
                """SELECT track_id FROM playlist_tracks
                   WHERE playlist_id = ? ORDER BY position, rowid""",
                (playlist_id,),
            ).fetchall()
            current = [row["track_id"] for row in rows]

            if len(track_ids) != len(set(track_ids)) or set(track_ids) != set(current):
                raise ValueError("track_ids must match the playlist tracks exactly.")

            for position, track_id in enumerate(track_ids):
                conn.execute(
                    """UPDATE playlist_tracks SET position = ?
                       WHERE playlist_id = ? AND track_id = ?""",
                    (position, playlist_id, track_id),
                )
            conn.commit()
        finally:
            conn.close()

    return list(track_ids)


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

        assert list_playlists() == []
        workout = create_playlist("Workout")
        chill = create_playlist("Chill")
        assert workout["name"] == "Workout" and workout["track_count"] == 0
        assert list_playlists() == [
            {"id": workout["id"], "name": "Workout", "track_count": 0},
            {"id": chill["id"], "name": "Chill", "track_count": 0},
        ]
        assert get_playlist(workout["id"]) == {
            "id": workout["id"],
            "name": "Workout",
            "track_ids": [],
        }

        assert add_track_to_playlist(workout["id"], "track-1") is True
        assert add_track_to_playlist(workout["id"], "track-1") is False
        assert add_track_to_playlist(workout["id"], "track-2") is True
        assert add_track_to_playlist(99999, "track-1") is None
        assert get_playlist(workout["id"])["track_ids"] == ["track-1", "track-2"]
        assert list_playlists()[0]["track_count"] == 2

        assert remove_track_from_playlist(workout["id"], "track-1") is True
        assert remove_track_from_playlist(workout["id"], "track-1") is False
        assert remove_track_from_playlist(99999, "track-1") is None
        assert get_playlist(workout["id"])["track_ids"] == ["track-2"]
        assert add_track_to_playlist(workout["id"], "track-3") is True
        assert get_playlist(workout["id"])["track_ids"] == ["track-2", "track-3"]

        reordered = reorder_playlist(workout["id"], ["track-3", "track-2"])
        assert reordered == ["track-3", "track-2"]
        assert get_playlist(workout["id"])["track_ids"] == ["track-3", "track-2"]
        assert reorder_playlist(workout["id"], ["track-2", "track-3"]) == [
            "track-2",
            "track-3",
        ]
        for invalid_order in (
            ["track-2"],
            ["track-2", "track-2"],
            ["track-2", "missing"],
        ):
            try:
                reorder_playlist(workout["id"], invalid_order)
            except ValueError:
                pass
            else:
                raise AssertionError(f"expected ValueError for {invalid_order}")
        assert reorder_playlist(99999, []) is None

        assert rename_playlist(workout["id"], "Gym") == {
            "id": workout["id"],
            "name": "Gym",
            "track_count": 2,
        }
        assert rename_playlist(99999, "Nope") is None
        assert list_playlists()[0]["name"] == "Gym"

        assert delete_playlist(chill["id"]) is True
        assert delete_playlist(chill["id"]) is False
        assert get_playlist(chill["id"]) is None
        assert get_playlist(workout["id"])["track_ids"] == ["track-2", "track-3"]
        conn = get_connection()
        orphan_count = conn.execute(
            "SELECT COUNT(*) FROM playlist_tracks WHERE playlist_id = ?",
            (chill["id"],),
        ).fetchone()[0]
        conn.close()
        assert orphan_count == 0

        assert get_track_metadata()[
            ("madvillain", "madvillainy", "meat grinder")
        ]["id"] == "track-2"

        assert get_lyrics("track-1") is None
        assert save_lyrics(
            "track-1",
            "lrclib",
            "[00:01.50]Hello",
            "Hello",
            False,
            False,
            "https://lrclib.net/lyrics/1",
        )["plain"] == "Hello"
        assert get_lyrics("track-1")["synced_lrc"] == "[00:01.50]Hello"
        save_lyrics(
            "track-1", "lrclib", None, "", True, False, "https://lrclib.net/lyrics/2"
        )
        cached_lyrics = get_lyrics("track-1")
        assert cached_lyrics["instrumental"] is True
        assert cached_lyrics["plain"] == ""

        add_favorite("Adele/25/Hello.mp3")
        legacy = create_playlist("Legacy")
        add_track_to_playlist(legacy["id"], "Adele/25/Hello.mp3")
        add_track_to_playlist(legacy["id"], "track-1")
        changed = migrate_track_ids({"Adele/25/Hello.mp3": "track-1"})
        assert changed == 2
        assert "Adele/25/Hello.mp3" not in get_favorites()
        assert is_favorite("track-1")
        assert get_playlist(legacy["id"])["track_ids"] == ["track-1"]

        print("database self-check OK")
