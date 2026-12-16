import argparse
import os
import sys

from config import (
    COPY_EXISTING,
    COPY_TO_LIBRARY,
    DELETE_STAGING_AFTER_COPY,
    LIBRARY_DIR,
    STAGING_DIR,
)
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
    parser.add_argument("-o", "--output", default=str(STAGING_DIR), help="Staging directory (default: %(default)s)")
    parser.add_argument("--library", default=None, help="Library directory (default: config library_dir)")
    parser.add_argument(
        "--sync-library",
        action="store_true",
        help="Copy staged MP3s to the library and exit (respects copy_existing)",
    )
    parser.add_argument(
        "--enrich",
        action="store_true",
        help="Backfill missing or stale metadata and exit",
    )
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


def download_artist(
    artist,
    staging_dir=str(STAGING_DIR),
    list_only=False,
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
    albums, artist_name = Discography(artist)
    songs = build_songs(albums, artist_name, list_only)

    if not list_only:
        download_many(
            songs,
            staging_dir,
            library_dir=library_dir,
            copy_to_library=copy_to_library,
            delete_staging_after_copy=delete_staging_after_copy,
            copy_existing=copy_existing,
        )

    return songs


def download_from_url(
    url,
    staging_dir=str(STAGING_DIR),
    list_only=False,
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
    name = get_video_title(url)
    if not name:
        raise LookupError("Could not read the YouTube video title.")

    return download_artist(
        name,
        staging_dir,
        list_only,
        library_dir=library_dir,
        copy_to_library=copy_to_library,
        delete_staging_after_copy=delete_staging_after_copy,
        copy_existing=copy_existing,
    )


def download_selection(
    tracks,
    staging_dir=str(STAGING_DIR),
    library_dir=LIBRARY_DIR,
    copy_to_library=COPY_TO_LIBRARY,
    delete_staging_after_copy=DELETE_STAGING_AFTER_COPY,
    copy_existing=COPY_EXISTING,
):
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

    download_many(
        songs,
        staging_dir,
        library_dir=library_dir,
        copy_to_library=copy_to_library,
        delete_staging_after_copy=delete_staging_after_copy,
        copy_existing=copy_existing,
    )
    return songs


def main():
    setup_logging()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    staging_dir = os.path.expanduser(args.output)
    library_dir = os.path.expanduser(args.library) if args.library else LIBRARY_DIR

    if args.sync_library:
        if not library_dir:
            raise SystemExit("library_dir is not configured; pass --library PATH.")

        sync_library(staging_dir, library_dir, COPY_EXISTING)
        return

    if args.enrich:
        from metadata import enrich_backfill

        report = enrich_backfill()
        tracks = report["tracks"]
        artists = report["artists"]
        albums = report["albums"]
        logger.info(
            "Metadata backfill: tracks enriched=%d skipped=%d errors=%d migrated=%d; "
            "artists enriched=%d skipped=%d errors=%d; "
            "albums enriched=%d skipped=%d errors=%d",
            tracks["enriched"], tracks["skipped"], tracks["errors"], tracks["migrated"],
            artists["enriched"], artists["skipped"], artists["errors"],
            albums["enriched"], albums["skipped"], albums["errors"],
        )
        return

    options = {
        "library_dir": library_dir,
        "copy_to_library": COPY_TO_LIBRARY,
        "delete_staging_after_copy": DELETE_STAGING_AFTER_COPY,
        "copy_existing": COPY_EXISTING,
    }

    try:
        if args.artist:
            download_artist(args.artist, staging_dir, args.list, **options)
        else:
            download_from_url(args.url, staging_dir, args.list, **options)
    except LookupError as e:
        raise SystemExit(e)


if __name__ == "__main__":
    main()
