"""On-demand lyrics lookup via LRCLIB and LRC parsing."""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from config import LYRICS_PROVIDER, LYRICS_TIMEOUT, LYRICS_USER_AGENT
from logger import get_logger

logger = get_logger(__name__)

LRCLIB_URL = "https://lrclib.net/api/get"
TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
WORD_TIME_RE = re.compile(r"<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>")


def _to_ms(minutes, seconds, fraction):
    milliseconds = int(fraction.ljust(3, "0")[:3]) if fraction else 0
    return int(minutes) * 60000 + int(seconds) * 1000 + milliseconds


def parse_lrc(lrc):
    """Parse LRC text into time-sorted [{time_ms, text}] lines."""
    if not lrc:
        return []

    lines = []

    for raw_line in lrc.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        matches = list(TIMESTAMP_RE.finditer(line))
        if not matches:
            continue

        text = WORD_TIME_RE.sub("", TIMESTAMP_RE.sub("", line)).strip()
        if not text:
            continue

        for match in matches:
            minutes, seconds, fraction = match.groups()
            lines.append({
                "time_ms": _to_ms(minutes, seconds, fraction),
                "text": text,
            })

    lines.sort(key=lambda item: item["time_ms"])
    return lines


def fetch_lyrics(track):
    """Fetch lyrics for a track dict; return None when unavailable."""
    provider = str(LYRICS_PROVIDER or "lrclib").lower()
    if provider != "lrclib":
        logger.warning("Unsupported lyrics provider: %s", provider)
        return None

    artist = (track.get("artist") or "").strip()
    title = (track.get("title") or "").strip()
    if not artist or not title:
        return None

    params = {"artist_name": artist, "track_name": title}
    album = (track.get("album") or "").strip()
    if album:
        params["album_name"] = album
    duration = track.get("duration")
    if duration:
        try:
            params["duration"] = int(round(float(duration)))
        except (TypeError, ValueError):
            pass

    url = f"{LRCLIB_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": LYRICS_USER_AGENT,
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=LYRICS_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            logger.info("No LRCLIB lyrics for %s — %s", artist, title)
        else:
            logger.warning(
                "LRCLIB returned %s for %s — %s", error.code, artist, title
            )
        return None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        logger.warning("LRCLIB lookup failed for %s — %s: %s", artist, title, error)
        return None

    if not isinstance(data, dict):
        return None

    instrumental = bool(data.get("instrumental"))
    synced = data.get("syncedLyrics") or ""
    plain = data.get("plainLyrics") or ""

    if not instrumental and not synced and not plain:
        return None

    if not plain and synced:
        plain = "\n".join(line["text"] for line in parse_lrc(synced))

    source_url = (
        f"https://lrclib.net/lyrics/{data['id']}" if data.get("id") else url
    )

    return {
        "provider": "lrclib",
        "synced_lrc": synced,
        "plain": plain,
        "instrumental": instrumental,
        "has_word_sync": bool(WORD_TIME_RE.search(synced)),
        "source_url": source_url,
    }


if __name__ == "__main__":
    parsed = parse_lrc(
        "[ar:Test]\n[00:01.50]Hello\n[00:03.25][00:05.00]World <00:03.50>again\n"
    )
    assert parsed == [
        {"time_ms": 1500, "text": "Hello"},
        {"time_ms": 3250, "text": "World again"},
        {"time_ms": 5000, "text": "World again"},
    ]
    assert WORD_TIME_RE.search("<00:03.50>")
    print("lyrics self-check OK")
