import urllib.request

from logger import get_logger
from mutagen.id3 import APIC, ID3, ID3NoHeaderError, TALB, TIT2, TPE1, TPE2, TPOS, TRCK, TYER

USER_AGENT = "yt-music-downloader/0.1"
_covers = {}

logger = get_logger(__name__)


def fetch_cover(url):
    if not url:
        return None

    if url in _covers:
        return _covers[url]

    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read()
            mime = response.headers.get_content_type() or "image/jpeg"
        _covers[url] = (data, mime)
        return _covers[url]
    except Exception as e:
        logger.debug(f"Cover unavailable: {e}")
        return None


def has_core_tags(path):
    try:
        tags = ID3(path)
    except (ID3NoHeaderError, OSError):
        return False

    return all(tags.get(key) for key in ("TIT2", "TPE1", "TALB"))


def write_tags(path, song, cover=None):
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()

    tags["TIT2"] = TIT2(encoding=3, text=[song["title"]])
    tags["TPE1"] = TPE1(encoding=3, text=[song["artist"]])
    tags["TPE2"] = TPE2(encoding=3, text=[song["artist"]])
    tags["TALB"] = TALB(encoding=3, text=[song["album"]])

    track = song.get("track_number")
    if track:
        total = song.get("total_tracks")
        tags["TRCK"] = TRCK(encoding=3, text=[f"{track}/{total}" if total else str(track)])

    disc = song.get("disc_number")
    if disc:
        total = song.get("total_discs")
        tags["TPOS"] = TPOS(encoding=3, text=[f"{disc}/{total}" if total else str(disc)])

    year = str(song.get("year") or "")[:4]
    if year:
        tags["TYER"] = TYER(encoding=3, text=[year])

    if cover:
        data, mime = cover
        tags.delall("APIC")
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))

    tags.update_to_v23()
    tags.save(path, v2_version=3)


if __name__ == "__main__":
    import os
    import tempfile

    song = {
        "title": "Test Track",
        "artist": "Test Artist",
        "album": "Test Album",
        "track_number": 3,
        "total_tracks": 11,
        "disc_number": 1,
        "total_discs": 1,
        "year": "2026",
    }

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test.mp3")
        open(path, "wb").close()

        assert not has_core_tags(path)
        write_tags(path, song, (b"fake-jpeg", "image/jpeg"))
        assert has_core_tags(path)

        tags = ID3(path, translate=False)
        assert str(tags["TIT2"]) == "Test Track"
        assert str(tags["TPE1"]) == "Test Artist"
        assert str(tags["TALB"]) == "Test Album"
        assert str(tags["TRCK"]) == "3/11"
        assert str(tags["TPOS"]) == "1/1"
        assert str(tags["TYER"]) == "2026"
        assert tags.getall("APIC")[0].data == b"fake-jpeg"

        with open(path, "rb") as handle:
            assert handle.read(5) == b"ID3\x03\x00"

    logger.info("tagging ok")
