"""SQLite cache for artist previews and download state."""

import json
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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS track_meta (
                    track_key TEXT PRIMARY KEY,
                    release_date TEXT,
                    isrc TEXT,
                    language TEXT,
                    label TEXT,
                    country TEXT,
                    raw_json TEXT,
                    source TEXT,
                    fetched_at INTEGER,
                    negative INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS genres (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS track_genres (
                    track_key TEXT NOT NULL,
                    genre_id INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    weight REAL DEFAULT 1,
                    PRIMARY KEY (track_key, genre_id, source)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS artist_meta (
                    artist_id TEXT PRIMARY KEY,
                    bio TEXT,
                    image_url TEXT,
                    country TEXT,
                    area TEXT,
                    tags_json TEXT,
                    similar_json TEXT,
                    fetched_at INTEGER,
                    negative INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS album_meta (
                    album_id TEXT PRIMARY KEY,
                    release_date TEXT,
                    label TEXT,
                    country TEXT,
                    tags_json TEXT,
                    fetched_at INTEGER,
                    negative INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT,
                    job_id INTEGER,
                    artist TEXT,
                    track_key TEXT,
                    created_at INTEGER NOT NULL,
                    read_at INTEGER
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_albums_artist ON albums (artist_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks (album_id)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_playlist_tracks_position "
                "ON playlist_tracks (playlist_id, position)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_track_genres_track "
                "ON track_genres (track_key)"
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
            """SELECT artists.id AS artist_id, artists.name AS artist,
                      albums.id AS album_id, albums.title AS album,
                      albums.type AS album_type, albums.year AS album_year,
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
        result.setdefault(key, {
            "id": row["id"],
            "duration": row["duration"],
            "artist_id": row["artist_id"],
            "album_id": row["album_id"],
            "album_type": row["album_type"],
            "year": row["album_year"],
        })

    return result


def get_cached_track(track_id):
    """Return title/artist/album metadata for a cached MusicBrainz track ID."""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT tracks.id, tracks.title, tracks.duration,
                      albums.id AS album_id, albums.title AS album,
                      albums.type AS album_type, albums.year AS year,
                      artists.id AS artist_id, artists.name AS artist
               FROM tracks
               JOIN albums ON tracks.album_id = albums.id
               JOIN artists ON albums.artist_id = artists.id
               WHERE tracks.id = ?""",
            (track_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "id": row["id"],
        "title": row["title"],
        "artist": row["artist"],
        "album": row["album"],
        "duration": row["duration"],
        "album_id": row["album_id"],
        "album_type": row["album_type"],
        "year": row["year"],
        "artist_id": row["artist_id"],
    }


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


def _json_text(value):
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def get_track_meta(track_key):
    """Return cached metadata for a track key, or None."""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT track_key, release_date, isrc, language, label, country,
                      raw_json, source, fetched_at, negative
               FROM track_meta WHERE track_key = ?""",
            (track_key,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "track_key": row["track_key"],
        "release_date": row["release_date"],
        "isrc": row["isrc"],
        "language": row["language"],
        "label": row["label"],
        "country": row["country"],
        "raw_json": row["raw_json"],
        "source": row["source"],
        "fetched_at": row["fetched_at"],
        "negative": bool(row["negative"]),
    }


def save_track_meta(track_key, data=None, source="musicbrainz", negative=False):
    """Insert or replace cached track metadata."""
    data = data or {}
    now = int(time.time())

    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO track_meta (
                       track_key, release_date, isrc, language, label, country,
                       raw_json, source, fetched_at, negative
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(track_key) DO UPDATE SET
                       release_date = excluded.release_date,
                       isrc = excluded.isrc,
                       language = excluded.language,
                       label = excluded.label,
                       country = excluded.country,
                       raw_json = excluded.raw_json,
                       source = excluded.source,
                       fetched_at = excluded.fetched_at,
                       negative = excluded.negative""",
                (
                    track_key,
                    data.get("release_date"),
                    data.get("isrc"),
                    data.get("language"),
                    data.get("label"),
                    data.get("country"),
                    _json_text(data.get("raw_json")),
                    data.get("source") or source,
                    int(data.get("fetched_at") or now),
                    int(bool(negative)),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return get_track_meta(track_key)


def get_artist_meta(artist_id):
    """Return cached artist metadata, or None."""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT artist_id, bio, image_url, country, area, tags_json,
                      similar_json, fetched_at, negative
               FROM artist_meta WHERE artist_id = ?""",
            (artist_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "artist_id": row["artist_id"],
        "bio": row["bio"],
        "image_url": row["image_url"],
        "country": row["country"],
        "area": row["area"],
        "tags_json": row["tags_json"],
        "similar_json": row["similar_json"],
        "fetched_at": row["fetched_at"],
        "negative": bool(row["negative"]),
    }


def save_artist_meta(artist_id, data=None, negative=False):
    """Insert or replace cached artist metadata."""
    data = data or {}
    now = int(time.time())

    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO artist_meta (
                       artist_id, bio, image_url, country, area, tags_json,
                       similar_json, fetched_at, negative
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(artist_id) DO UPDATE SET
                       bio = excluded.bio,
                       image_url = excluded.image_url,
                       country = excluded.country,
                       area = excluded.area,
                       tags_json = excluded.tags_json,
                       similar_json = excluded.similar_json,
                       fetched_at = excluded.fetched_at,
                       negative = excluded.negative""",
                (
                    artist_id,
                    data.get("bio"),
                    data.get("image_url"),
                    data.get("country"),
                    data.get("area"),
                    _json_text(data.get("tags_json")),
                    _json_text(data.get("similar_json")),
                    int(data.get("fetched_at") or now),
                    int(bool(negative)),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return get_artist_meta(artist_id)


def get_album_meta(album_id):
    """Return cached album metadata, or None."""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT album_id, release_date, label, country, tags_json,
                      fetched_at, negative
               FROM album_meta WHERE album_id = ?""",
            (album_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "album_id": row["album_id"],
        "release_date": row["release_date"],
        "label": row["label"],
        "country": row["country"],
        "tags_json": row["tags_json"],
        "fetched_at": row["fetched_at"],
        "negative": bool(row["negative"]),
    }


def save_album_meta(album_id, data=None, negative=False):
    """Insert or replace cached album metadata."""
    data = data or {}
    now = int(time.time())

    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO album_meta (
                       album_id, release_date, label, country, tags_json,
                       fetched_at, negative
                   ) VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(album_id) DO UPDATE SET
                       release_date = excluded.release_date,
                       label = excluded.label,
                       country = excluded.country,
                       tags_json = excluded.tags_json,
                       fetched_at = excluded.fetched_at,
                       negative = excluded.negative""",
                (
                    album_id,
                    data.get("release_date"),
                    data.get("label"),
                    data.get("country"),
                    _json_text(data.get("tags_json")),
                    int(data.get("fetched_at") or now),
                    int(bool(negative)),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    return get_album_meta(album_id)


def get_track_genres(track_key):
    """Return canonical genre names for a track, strongest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT genres.name, MAX(track_genres.weight) AS weight
               FROM track_genres
               JOIN genres ON genres.id = track_genres.genre_id
               WHERE track_genres.track_key = ?
               GROUP BY genres.name
               ORDER BY weight DESC, genres.name COLLATE NOCASE""",
            (track_key,),
        ).fetchall()
    finally:
        conn.close()

    return [row["name"] for row in rows]


def set_track_genres(track_key, items):
    """Replace a track's genres; items are names or {name, source, weight}."""
    entries = []
    for item in items or []:
        if isinstance(item, dict):
            name = str(item.get("name") or "").strip()
            source = str(item.get("source") or "musicbrainz").strip() or "musicbrainz"
            try:
                weight = float(item.get("weight", 1))
            except (TypeError, ValueError):
                weight = 1.0
        else:
            name = str(item or "").strip()
            source = "musicbrainz"
            weight = 1.0
        if name:
            entries.append((name, source, weight))

    with _lock:
        conn = get_connection()
        try:
            conn.execute("DELETE FROM track_genres WHERE track_key = ?", (track_key,))
            for name, source, weight in entries:
                conn.execute(
                    "INSERT OR IGNORE INTO genres (name) VALUES (?)", (name,)
                )
                genre_id = conn.execute(
                    "SELECT id FROM genres WHERE name = ?", (name,)
                ).fetchone()["id"]
                conn.execute(
                    """INSERT INTO track_genres (track_key, genre_id, source, weight)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(track_key, genre_id, source) DO UPDATE SET
                           weight = excluded.weight""",
                    (track_key, genre_id, source, weight),
                )
            conn.commit()
        finally:
            conn.close()

    return get_track_genres(track_key)


def get_all_genres():
    """Return all known canonical genre names."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT name FROM genres ORDER BY name COLLATE NOCASE"
        ).fetchall()
    finally:
        conn.close()
    return [row["name"] for row in rows]


def find_artist_id_by_name(name):
    """Resolve a known MusicBrainz artist ID from cached tables."""
    target = (name or "").strip().casefold()
    if not target:
        return None

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id FROM artists WHERE name = ? COLLATE NOCASE", (name.strip(),)
        ).fetchone()
        if row:
            return row["id"]

        rows = conn.execute(
            "SELECT artist_id, tags_json FROM artist_meta"
        ).fetchall()
    finally:
        conn.close()

    for row in rows:
        try:
            tags = json.loads(row["tags_json"] or "")
        except (TypeError, ValueError):
            continue
        if (
            isinstance(tags, dict)
            and str(tags.get("name") or "").strip().casefold() == target
        ):
            return row["artist_id"]
    return None


def get_local_track_mapping():
    """Return {relpath: track_key} recorded when local keys were enriched."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT track_key, raw_json FROM track_meta
               WHERE raw_json LIKE '%local_relpath%'"""
        ).fetchall()
    finally:
        conn.close()

    mapping = {}
    for row in rows:
        try:
            raw = json.loads(row["raw_json"] or "")
        except (TypeError, ValueError):
            continue
        if isinstance(raw, dict) and raw.get("local_relpath"):
            mapping[raw["local_relpath"]] = row["track_key"]
    return mapping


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

                for table in ("lyrics", "track_meta"):
                    old_row = conn.execute(
                        f"SELECT 1 FROM {table} WHERE track_key = ?", (old,)
                    ).fetchone()
                    if not old_row:
                        continue
                    new_row = conn.execute(
                        f"SELECT 1 FROM {table} WHERE track_key = ?", (new,)
                    ).fetchone()
                    if new_row:
                        conn.execute(
                            f"DELETE FROM {table} WHERE track_key = ?", (old,)
                        )
                    else:
                        conn.execute(
                            f"UPDATE {table} SET track_key = ? WHERE track_key = ?",
                            (new, old),
                        )
                    changed += 1

                genre_rows = conn.execute(
                    """SELECT genre_id, source FROM track_genres
                       WHERE track_key = ?""",
                    (old,),
                ).fetchall()
                for row in genre_rows:
                    conn.execute(
                        """INSERT OR IGNORE INTO track_genres (
                               track_key, genre_id, source, weight
                           )
                           SELECT ?, genre_id, source, weight
                           FROM track_genres
                           WHERE track_key = ? AND genre_id = ? AND source = ?""",
                        (new, old, row["genre_id"], row["source"]),
                    )
                    conn.execute(
                        """DELETE FROM track_genres
                           WHERE track_key = ? AND genre_id = ? AND source = ?""",
                        (old, row["genre_id"], row["source"]),
                    )
                    changed += 1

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


def add_notification(
    type,
    title,
    body="",
    job_id=None,
    artist="",
    track_key="",
):
    """Insert a notification and return its ID."""
    with _lock:
        conn = get_connection()
        try:
            cursor = conn.execute(
                """INSERT INTO notifications
                   (type, title, body, job_id, artist, track_key, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (type, title, body, job_id, artist, track_key, int(time.time())),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()


def list_notifications(limit=50):
    """Return the newest notifications, newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT id, type, title, body, job_id, artist, track_key,
                      created_at, read_at
               FROM notifications
               ORDER BY created_at DESC, id DESC LIMIT ?""",
            (int(limit),),
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def unread_count():
    """Return the number of unread notifications."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE read_at IS NULL"
        ).fetchone()[0]
    finally:
        conn.close()


def mark_notification_read(notification_id):
    """Mark one notification as read (idempotent)."""
    with _lock:
        conn = get_connection()
        try:
            conn.execute(
                """UPDATE notifications SET read_at = ?
                   WHERE id = ? AND read_at IS NULL""",
                (int(time.time()), notification_id),
            )
            conn.commit()
        finally:
            conn.close()


def mark_all_notifications_read():
    """Mark every unread notification as read and return the updated count."""
    with _lock:
        conn = get_connection()
        try:
            cursor = conn.execute(
                "UPDATE notifications SET read_at = ? WHERE read_at IS NULL",
                (int(time.time()),),
            )
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()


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

        assert get_track_meta("track-1") is None
        track_meta = save_track_meta(
            "track-1",
            {
                "release_date": "2004-03-23",
                "isrc": "USXX10000001",
                "language": "eng",
                "label": "Stones Throw",
                "country": "US",
                "raw_json": '{"ok": true}',
            },
            source="musicbrainz",
        )
        assert track_meta["release_date"] == "2004-03-23"
        assert track_meta["label"] == "Stones Throw"
        assert track_meta["negative"] is False
        save_track_meta("negative-track", negative=True)
        assert get_track_meta("negative-track")["negative"] is True

        assert get_artist_meta("artist-1") is None
        artist_meta = save_artist_meta(
            "artist-1",
            {
                "bio": "Producer",
                "image_url": "https://example.com/artist.jpg",
                "country": "US",
                "area": "New York",
                "tags_json": ["Hip-Hop"],
                "similar_json": [{"name": "MF DOOM"}],
            },
        )
        assert artist_meta["bio"] == "Producer"
        assert artist_meta["similar_json"] == '[{"name": "MF DOOM"}]'
        assert save_artist_meta("artist-2", negative=True)["negative"] is True

        assert get_album_meta("rg-1") is None
        album_meta = save_album_meta(
            "rg-1",
            {
                "release_date": "2004-03-23",
                "label": "Stones Throw",
                "country": "US",
                "tags_json": ["Hip-Hop"],
            },
        )
        assert album_meta["label"] == "Stones Throw"
        assert save_album_meta("rg-2", negative=True)["negative"] is True

        assert get_track_genres("track-1") == []
        assert set_track_genres(
            "track-1",
            [
                {"name": "Hip-Hop", "source": "musicbrainz", "weight": 1.0},
                {"name": "Jazz", "source": "lastfm", "weight": 0.5},
                "Hip-Hop",
            ],
        ) == ["Hip-Hop", "Jazz"]
        assert get_all_genres() == ["Hip-Hop", "Jazz"]
        set_track_genres("track-2", ["Jazz"])
        assert get_track_genres("track-2") == ["Jazz"]
        assert get_all_genres() == ["Hip-Hop", "Jazz"]

        save_track_meta(
            "mbid-local",
            {"raw_json": '{"local_relpath": "Artist/Album/Track.mp3"}'},
        )
        assert get_local_track_mapping()["Artist/Album/Track.mp3"] == "mbid-local"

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

        save_lyrics("legacy-key", "lrclib", None, "Old", False, False, None)
        save_track_meta("legacy-key", {"release_date": "1999"})
        set_track_genres("legacy-key", ["Rock"])
        migrate_track_ids({"legacy-key": "new-key"})
        assert get_lyrics("legacy-key") is None
        assert get_lyrics("new-key")["plain"] == "Old"
        assert get_track_meta("legacy-key") is None
        assert get_track_meta("new-key")["release_date"] == "1999"
        assert get_track_genres("new-key") == ["Rock"]

        first_id = add_notification(
            "search_done",
            "Search ready: Madvillain",
            "2 releases · 3 tracks",
            job_id=7,
            artist="Madvillain",
        )
        second_id = add_notification(
            "download_done",
            "Download complete",
            "Madvillainy",
            job_id=8,
        )
        assert unread_count() == 2
        listed = list_notifications()
        assert [row["id"] for row in listed] == [second_id, first_id]
        assert listed[1]["type"] == "search_done"
        assert listed[1]["job_id"] == 7
        assert listed[1]["artist"] == "Madvillain"
        assert listed[1]["read_at"] is None
        assert list_notifications(limit=1)[0]["id"] == second_id

        mark_notification_read(first_id)
        assert unread_count() == 1
        assert list_notifications()[1]["read_at"] is not None
        mark_notification_read(first_id)
        assert unread_count() == 1
        assert mark_all_notifications_read() == 1
        assert unread_count() == 0
        assert mark_all_notifications_read() == 0
        assert all(row["read_at"] is not None for row in list_notifications())

        print("database self-check OK")
