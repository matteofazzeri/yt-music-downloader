import argparse
import os

from music import *
from webscraping import get_video_title

DEFAULT_URL = "https://www.youtube.com/watch?v=xFYQQPAOz7Y"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Download an artist's album discography from MusicBrainz as MP3 files."
    )
    parser.add_argument("url", nargs="?", default=DEFAULT_URL, help="YouTube music video URL")
    parser.add_argument("-a", "--artist", help="Artist name; skips the YouTube title lookup")
    parser.add_argument("-l", "--list", action="store_true", help="Print YouTube links without downloading")
    parser.add_argument("-o", "--output", default="downloads", help="Output directory (default: downloads)")
    return parser.parse_args()


def main():
    args = parse_args()
    output_dir = os.path.expanduser(args.output)

    name = args.artist or get_video_title(args.url)
    if not name:
        raise SystemExit("Could not read the YouTube video title.")

    try:
        albums, artist = Discography(name)
    except LookupError as e:
        raise SystemExit(e)

    songs = []

    for album, tracks in albums:
        for song in tracks:
            print(f"{album}: {song['title']}")

            video_id = search_song(artist=artist, track=song["title"])
            video_url = get_url(video_id)

            if not video_url:
                print(f"  no YouTube match, skipped: {artist} - {song['title']}")
                continue

            if args.list:
                print(video_url)
            else:
                songs.append((video_url, artist, album, song["title"]))

    if not args.list:
        download_many(songs, output_dir)


if __name__ == "__main__":
    main()
