import os
import shutil
import threading
import time
from functools import partial
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yt_dlp
import musicbrainzngs
from ytmusicapi import YTMusic

from config import (
    COPY_EXISTING,
    COPY_TO_LIBRARY,
    DELETE_STAGING_AFTER_COPY,
    LIBRARY_DIR,
    STAGING_DIR,
)
from database import mark_track_downloaded
from logger import get_logger
from stringEdit import *
from tagging import fetch_cover, has_core_tags, write_tags

try:
    import imageio_ffmpeg
    FFMPEG_LOCATION = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_LOCATION = None

ytmusic = YTMusic()

logger = get_logger(__name__)

# musicbrainzngs keeps rate-limit state in module globals; the search and
# download workers may call it at the same time, so serialize every request.
_mb_lock = threading.RLock()


def _mb_call(call, *args, **kwargs):
    with _mb_lock:
        return call(*args, **kwargs)


MIN_DURATION = 60000
SKIP_KEYWORDS = {"interlude", "skit", "intro", "outro", "remix", "album", "remastered"}
MP3_QUALITY = "320"  # source audio is already lossy; 320 kbps is the best MP3 output


def _is_release_type(rg, primary_type):
    return rg.get("primary-type") == primary_type and not rg.get("secondary-type-list")


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _release_group_songs(rg):
    try:
        rg_data = _mb_call(
            musicbrainzngs.get_release_group_by_id, rg["id"], includes=["releases"]
        )

        releases = rg_data["release-group"].get("release-list", [])

        if not releases:
            return []

        release_id = releases[0]["id"]

        rs = _mb_call(
            musicbrainzngs.get_release_by_id, id=release_id, includes=["recordings"]
        )
        release = rs["release"]

        logger.info(f"Fetching release group tracks for: {rg['title']}")

        album = rg["title"]
        year = (rg.get("first-release-date") or release.get("date") or "")[:4]
        media = release.get("medium-list", [])
        total_discs = len(media)
        cover_url = f"https://coverartarchive.org/release-group/{rg['id']}/front-500"

        songs = []

        for medium in media:
            disc_number = _int(medium.get("position"), 1)
            tracks = medium.get("track-list", [])
            total_tracks = _int(medium.get("track-count"), len(tracks))

            for index, track in enumerate(tracks, 1):
                title = track["recording"]["title"].lower()
                length = track.get("length") or track["recording"].get("length")

                if not length:
                    continue

                if int(length) < MIN_DURATION:
                    continue

                if any(k in title for k in SKIP_KEYWORDS):
                    continue

                songs.append({
                    "id": track["id"],
                    "title": track["recording"]["title"],
                    "recording_id": track["recording"]["id"],
                    "length": int(length),
                    "album": album,
                    "track_number": _int(track.get("position"), index),
                    "total_tracks": total_tracks,
                    "disc_number": disc_number,
                    "total_discs": total_discs,
                    "year": year,
                    "cover_url": cover_url,
                })

        return songs

    except Exception as e:
        logger.error(f"Error fetching tracks for {rg['title']}: {e}")
        return []


def _artist_release_groups(music_video_title):
    _mb_call(musicbrainzngs.set_useragent, "yt-music-downloader", "0.0.1")
    _mb_call(musicbrainzngs.set_rate_limit, 1)

    artist_id = None
    artist_name = None
    result = _mb_call(musicbrainzngs.search_artists, artist=music_video_title)
    for artist in result.get("artist-list", []):
        logger.debug(f"MusicBrainz artist match: {artist['id']}: {artist['name']}")
        if artist["name"].lower() in music_video_title.lower():
            artist_name = artist["name"]
            artist_id = artist["id"]
            break

    if not artist_id:
        raise LookupError(f"No MusicBrainz artist matched {music_video_title!r}")

    limit = 100
    offset = 0
    rgs = []

    while True:
        logger.info(f"Fetching release groups {offset}-{offset + limit}")
        page_rgs = _mb_call(
            musicbrainzngs.browse_release_groups,
            artist=artist_id,
            limit=limit,
            offset=offset,
        )
        batch = page_rgs.get("release-group-list", [])
        rgs += batch
        if len(batch) < limit:
            break
        offset += limit

    return rgs, artist_name, artist_id


def Discography(music_video_title):
    rgs, artist_name, _ = _artist_release_groups(music_video_title)

    albums = []

    for rg in rgs:
        if not _is_release_type(rg, "Album"):
            continue

        songs = _release_group_songs(rg)

        if songs:
            albums.append((rg["title"], songs))

    album_titles = {base_title(song["title"]) for _, songs in albums for song in songs}
    album_recording_ids = {song["recording_id"] for _, songs in albums for song in songs}

    singles = []
    single_titles = set()
    single_recording_ids = set()

    for rg in rgs:
        if not _is_release_type(rg, "Single"):
            continue

        for song in _release_group_songs(rg):
            title = base_title(song["title"])

            if title in album_titles or song["recording_id"] in album_recording_ids:
                continue

            if title in single_titles or song["recording_id"] in single_recording_ids:
                continue

            single_titles.add(title)
            single_recording_ids.add(song["recording_id"])
            singles.append(song)

    if singles:
        for number, song in enumerate(singles, 1):
            song["album"] = "Singles"
            song["track_number"] = number
            song["total_tracks"] = len(singles)
            song["disc_number"] = 1
            song["total_discs"] = 1
        albums.append(("Singles", singles))

    logger.info(f"Found {len(albums)} albums and {len(singles)} singles for {artist_name}")

    return albums, artist_name


def preview_artist(artist_name):
    start_time = time.time()
    rgs, matched_name, artist_id = _artist_release_groups(artist_name)

    releases = []

    for rg in rgs:
        if not (_is_release_type(rg, "Album") or _is_release_type(rg, "Single")):
            continue

        songs = _release_group_songs(rg)

        if not songs:
            continue

        releases.append({
            "id": rg["id"],
            "title": rg["title"],
            "type": rg["primary-type"],
            "year": songs[0].get("year", ""),
            "cover_url": songs[0].get("cover_url", ""),
            "tracks": [
                {
                    "id": song["id"],
                    "title": song["title"],
                    "duration": round(song["length"] / 1000),
                    "is_downloaded": False,
                }
                for song in songs
            ],
        })

    elapsed = time.time() - start_time
    logger.info(f"Preview completed for {matched_name} in {elapsed:.1f}s ({len(releases)} releases)")

    return {"id": artist_id, "artist": matched_name, "releases": releases}


def is_match(result, track):
    title = normalize(result.get("title", ""))
    track_n = normalize(track)

    return bool(track_n) and track_n in title and not any(k in title for k in SKIP_KEYWORDS)


def search_song(artist, track):
    results = ytmusic.search(f"{artist} {track}")
    for r in results:
        if r.get("resultType") not in ("song", "video"):
            continue
        if is_match(r, track):
            logger.info(f"YT match found: {r.get('title', '')}")
            return r.get("videoId")

    return None


def get_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}" if video_id else None


def _track_path(root, song):
    return (
        Path(root).expanduser().resolve()
        / safe_filename(song["artist"])
        / safe_filename(song["album"])
        / (safe_filename(song["title"]) + ".mp3")
    )


def already_downloaded(song, staging_dir, library_dir=None):
    """Return the existing MP3 path from staging or library, or None."""
    for root in (staging_dir, library_dir):
        if not root:
            continue

        path = _track_path(root, song)

        if path.is_file():
            return path

    return None


def _copy_atomic(source, destination, copy_existing):
    """Copy source to destination through a temp file in the destination dir."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists() and copy_existing != "overwrite":
        logger.info(f"Library copy skipped (exists): {destination}")
        return False

    temp = destination.with_name(destination.name + ".tmp")

    try:
        shutil.copy2(source, temp)
        os.replace(temp, destination)
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError as e:
            logger.warning(f"Could not remove temporary copy {temp}: {e}")

    logger.info(f"Copied to library: {destination}")
    return True


def _publish_track(
    staging_path,
    staging_dir,
    library_dir,
    copy_to_library,
    delete_staging_after_copy,
    copy_existing,
):
    """Copy a staged MP3 to the library and return the path to record in the DB."""
    staging_root = Path(staging_dir).expanduser().resolve()
    library_root = Path(library_dir).expanduser().resolve() if library_dir else None

    if not copy_to_library or not library_root or library_root == staging_root:
        return staging_path

    try:
        relpath = Path(staging_path).resolve().relative_to(staging_root)
    except ValueError:
        logger.warning(f"Staging file is outside {staging_root}: {staging_path}")
        return staging_path

    destination = library_root / relpath

    try:
        copied = _copy_atomic(staging_path, destination, copy_existing)
    except Exception as e:
        logger.warning(f"Library copy failed for {destination}: {e} (kept in staging)")
        return staging_path

    if not destination.exists():
        return staging_path

    if copied and delete_staging_after_copy:
        try:
            Path(staging_path).unlink()
            logger.info(f"Removed staging copy: {staging_path}")
        except OSError as e:
            logger.warning(f"Could not remove staging copy {staging_path}: {e}")

    return destination


def download_audio(
    song,
    staging_dir,
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
    url = song["url"]
    artist = song["artist"]
    album = song["album"]
    track = song["title"]

    staged_path = _track_path(staging_dir, song)
    existing = already_downloaded(song, staging_dir, library_dir)

    if existing:
        if not has_core_tags(str(existing)):
            write_tags(str(existing), song, fetch_cover(song.get("cover_url")))
            logger.info(f"Tagged existing: {track}")
        else:
            logger.debug(f"Skipped (exists): {track}")

        final_path = existing

        if staged_path.is_file():
            final_path = _publish_track(
                staged_path,
                staging_dir,
                library_dir,
                copy_to_library,
                delete_staging_after_copy,
                copy_existing,
            )

        mark_track_downloaded(artist, album, track, str(final_path))
        return

    staged_path.parent.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(staged_path.with_suffix("")) + ".%(ext)s",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": MP3_QUALITY,
        }],
    }

    if FFMPEG_LOCATION:
        ydl_opts["ffmpeg_location"] = FFMPEG_LOCATION

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    if not staged_path.is_file():
        raise FileNotFoundError(f"MP3 was not created: {staged_path}")

    write_tags(str(staged_path), song, fetch_cover(song.get("cover_url")))

    final_path = _publish_track(
        staged_path,
        staging_dir,
        library_dir,
        copy_to_library,
        delete_staging_after_copy,
        copy_existing,
    )

    mark_track_downloaded(artist, album, track, str(final_path))
    logger.info(f"Downloaded: {track}")


def safe_download(
    song,
    staging_dir,
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
    track = song["title"]

    for attempt in range(1, 4):
        try:
            download_audio(
                song,
                staging_dir,
                library_dir=library_dir,
                copy_to_library=copy_to_library,
                delete_staging_after_copy=delete_staging_after_copy,
                copy_existing=copy_existing,
            )
            return
        except Exception as e:
            logger.warning(f"Attempt {attempt}/3 failed for {track}: {e}")
            if attempt < 3:
                time.sleep(attempt * 2)

    logger.error(f"Failed permanently: {track} : {song['url']}")


def sync_library(staging_dir, library_dir, copy_existing=COPY_EXISTING):
    """Copy every staged MP3 into the library, preserving the folder structure."""
    stats = {"copied": 0, "skipped": 0, "errors": 0}
    staging_root = Path(staging_dir).expanduser().resolve()
    library_root = Path(library_dir).expanduser().resolve()

    if staging_root == library_root:
        logger.warning("Staging and library are the same directory; nothing to sync.")
        return stats

    if not staging_root.is_dir():
        logger.warning(f"Staging directory does not exist: {staging_root}")
        return stats

    for dirpath, dirnames, filenames in os.walk(staging_root):
        dirnames.sort()

        for name in sorted(filenames):
            if not name.lower().endswith(".mp3"):
                continue

            source = Path(dirpath) / name
            destination = library_root / source.relative_to(staging_root)

            try:
                if _copy_atomic(source, destination, copy_existing):
                    stats["copied"] += 1
                else:
                    stats["skipped"] += 1
            except Exception as e:
                stats["errors"] += 1
                logger.warning(f"Library sync failed for {destination}: {e}")

    logger.info(
        "Library sync: %d copied, %d skipped, %d errors",
        stats["copied"],
        stats["skipped"],
        stats["errors"],
    )

    return stats


def download_many(
    songs,
    staging_dir=str(STAGING_DIR),
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
    if not songs:
        logger.info("Nothing to download.")
        return

    task = partial(
        safe_download,
        staging_dir=staging_dir,
        library_dir=library_dir,
        copy_to_library=copy_to_library,
        delete_staging_after_copy=delete_staging_after_copy,
        copy_existing=copy_existing,
    )

    with ThreadPoolExecutor(max_workers=5) as executor:
        list(executor.map(task, songs))


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / "staging"
        library = Path(tmp) / "library"
        song = {"artist": "Self Check", "album": "Copy", "title": "Track", "url": ""}

        source = _track_path(staging, song)
        source.parent.mkdir(parents=True)
        source.write_bytes(b"staged")

        assert already_downloaded(song, staging, library) == source
        assert sync_library(staging, library, "skip") == {
            "copied": 1, "skipped": 0, "errors": 0,
        }

        destination = _track_path(library, song)
        assert destination.read_bytes() == b"staged"
        assert not list(Path(tmp).rglob("*.tmp"))

        source.write_bytes(b"updated")
        assert sync_library(staging, library, "skip") == {
            "copied": 0, "skipped": 1, "errors": 0,
        }
        assert destination.read_bytes() == b"staged"

        assert sync_library(staging, library, "overwrite") == {
            "copied": 1, "skipped": 0, "errors": 0,
        }
        assert destination.read_bytes() == b"updated"
        assert not list(Path(tmp).rglob("*.tmp"))

        print("music copy self-check OK")
