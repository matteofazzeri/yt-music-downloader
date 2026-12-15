import argparse
import os
import sys

from config import STAGING_DIR
from logger import get_logger, setup_logging
from music import *
from webscraping import get_video_title

DEFAULT_URL = "https://www.youtube.com/watch?v=xFYQQPAOz7Y"

logger = get_logger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Download an artist's album discography from MusicBrainz as MP3 files."
    )
    parser.add_argument("url", nargs="?", default=DEFAULT_URL, help="YouTube music video URL")
    parser.add_argument("-a", "--artist", help="Artist name; skips the YouTube title lookup")
    parser.add_argument("-l", "--list", action="store_true", help="Print YouTube links without downloading")
    parser.add_argument("-o", "--output", default=str(STAGING_DIR), help="Output directory (default: %(default)s)")
    return parser.parse_args()


def build_songs(albums, artist, list_only=False):
    songs = []

    for album, tracks in albums:
        for song in tracks:
            logger.info(f"{album}: {song['title']}")

            video_id = search_song(artist=artist, track=song["title"])
            video_url = get_url(video_id)

            if not video_url:
                logger.warning(f"  no YouTube match, skipped: {artist} - {song['title']}")
                continue

            if list_only:
                logger.info(video_url)
                continue

            entry = dict(song)
            entry.update({
                "url": video_url,
                "artist": artist,
                "album": song.get("album") or album,
            })
            songs.append(entry)

    return songs


def download_artist(artist, output_dir=str(STAGING_DIR), list_only=False):
    albums, artist_name = Discography(artist)
    songs = build_songs(albums, artist_name, list_only)

    if not list_only:
        download_many(songs, output_dir)

    return songs


def download_from_url(url, output_dir=str(STAGING_DIR), list_only=False):
    name = get_video_title(url)
    if not name:
        raise LookupError("Could not read the YouTube video title.")

    return download_artist(name, output_dir, list_only)


def download_selection(tracks, output_dir=str(STAGING_DIR)):
    songs = []

    for track in tracks:
        title = (track.get("title") or "").strip()
        artist = (track.get("artist") or "").strip()
        album = (track.get("album") or "").strip() or "Singles"

        if not title or not artist:
            logger.warning(f"Skipped invalid selection: {track}")
            continue

        video_id = search_song(artist=artist, track=title)
        video_url = get_url(video_id)

        if not video_url:
            logger.warning(f"  no YouTube match, skipped: {artist} - {title}")
            continue

        songs.append({
            "title": title,
            "artist": artist,
            "album": album,
            "url": video_url,
        })

    download_many(songs, output_dir)
    return songs


def main():
    setup_logging()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    output_dir = os.path.expanduser(args.output)

    try:
        if args.artist:
            download_artist(args.artist, output_dir, args.list)
        else:
            download_from_url(args.url, output_dir, args.list)
    except LookupError as e:
        raise SystemExit(e)


if __name__ == "__main__":
    main()
