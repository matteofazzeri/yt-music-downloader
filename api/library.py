"""Library scanning, cover extraction, and job log helpers."""

import io
import os
import threading
from functools import lru_cache
from pathlib import Path

from mutagen.id3 import ID3
from mutagen.mp3 import MP3


class JobLog(io.StringIO):
    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()

    def write(self, text):
        with self.lock:
            return super().write(text)

    def getvalue(self):
        with self.lock:
            return super().getvalue()


def _parse_number(value):
    if not value:
        return None

    try:
        return int(str(value).split("/")[0])
    except ValueError:
        return None


def scan_library(root):
    tracks = []

    if not os.path.isdir(root):
        return tracks

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()

        for name in sorted(filenames):
            if not name.lower().endswith(".mp3"):
                continue

            path = os.path.join(dirpath, name)
            relpath = os.path.relpath(path, root).replace(os.sep, "/")
            parts = relpath.split("/")

            artist = parts[0] if len(parts) >= 2 else "Unknown Artist"
            album = parts[-2] if len(parts) >= 3 else "Unknown Album"
            title = os.path.splitext(name)[0]
            track_number = None
            disc_number = None
            year = None
            duration = None
            has_cover = False

            try:
                audio = MP3(path)
                duration = round(audio.info.length, 1) if audio.info else None
                tags = audio.tags

                if tags:
                    def tag_text(key):
                        frame = tags.get(key)
                        text = getattr(frame, "text", None)
                        return str(text[0]) if text else None

                    title = tag_text("TIT2") or title
                    artist = tag_text("TPE1") or tag_text("TPE2") or artist
                    album = tag_text("TALB") or album
                    track_number = _parse_number(tag_text("TRCK"))
                    disc_number = _parse_number(tag_text("TPOS"))
                    year = (tag_text("TYER") or tag_text("TDRC") or "")[:4] or None
                    has_cover = bool(tags.getall("APIC"))
            except Exception:
                pass

            tracks.append({
                "id": relpath,
                "relpath": relpath,
                "title": title,
                "artist": artist,
                "album": album,
                "track": track_number,
                "disc": disc_number,
                "year": year,
                "duration": duration,
                "has_cover": has_cover,
            })

    tracks.sort(key=lambda t: (
        t["artist"].casefold(),
        t["album"].casefold(),
        t["track"] or 0,
        t["title"].casefold(),
    ))
    return tracks


def _media_path(root, relpath):
    root = Path(root).resolve()
    path = (root / relpath).resolve()

    if not path.is_relative_to(root):
        return None

    return path


@lru_cache(maxsize=512)
def _read_cover(path, mtime):
    try:
        tags = ID3(path)
    except Exception:
        return None

    pictures = tags.getall("APIC")
    if not pictures:
        return None

    return pictures[0].data, pictures[0].mime
