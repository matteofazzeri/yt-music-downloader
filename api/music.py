import os
import time
from functools import partial
from concurrent.futures import ThreadPoolExecutor

import yt_dlp
import musicbrainzngs
from ytmusicapi import YTMusic

from config import STAGING_DIR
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
        rg_data = musicbrainzngs.get_release_group_by_id(rg["id"], includes=["releases"])

        releases = rg_data["release-group"].get("release-list", [])

        if not releases:
            return []

        release_id = releases[0]["id"]

        rs = musicbrainzngs.get_release_by_id(id=release_id, includes=["recordings"])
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
    musicbrainzngs.set_useragent("linkthatartist", "0.0.1")
    musicbrainzngs.set_rate_limit(1)

    artist_id = None
    artist_name = None
    result = musicbrainzngs.search_artists(artist=music_video_title)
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
        page_rgs = musicbrainzngs.browse_release_groups(artist=artist_id, limit=limit, offset=offset)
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


def download_audio(song, output_dir):
    url = song["url"]
    artist = song["artist"]
    album = song["album"]
    track = song["title"]

    target = os.path.join(
        output_dir,
        safe_filename(artist),
        safe_filename(album),
        safe_filename(track),
    )
    mp3_path = target + ".mp3"

    if os.path.exists(mp3_path):
        if not has_core_tags(mp3_path):
            write_tags(mp3_path, song, fetch_cover(song.get("cover_url")))
            logger.info(f"Tagged existing: {track}")
        else:
            logger.debug(f"Skipped (exists): {track}")
        mark_track_downloaded(artist, album, track, mp3_path)
        return

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": target + ".%(ext)s",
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

    if not os.path.exists(mp3_path):
        raise FileNotFoundError(f"MP3 was not created: {mp3_path}")

    write_tags(mp3_path, song, fetch_cover(song.get("cover_url")))
    mark_track_downloaded(artist, album, track, mp3_path)
    logger.info(f"Downloaded: {track}")


def safe_download(song, output_dir):
    track = song["title"]

    for attempt in range(1, 4):
        try:
            download_audio(song, output_dir)
            return
        except Exception as e:
            logger.warning(f"Attempt {attempt}/3 failed for {track}: {e}")
            if attempt < 3:
                time.sleep(attempt * 2)

    logger.error(f"Failed permanently: {track} : {song['url']}")


def download_many(songs, output_dir=str(STAGING_DIR)):
    if not songs:
        logger.info("Nothing to download.")
        return

    with ThreadPoolExecutor(max_workers=5) as executor:
        list(executor.map(partial(safe_download, output_dir=output_dir), songs))
