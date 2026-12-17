"""Persistent metadata enrichment from MusicBrainz and Last.fm."""

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import musicbrainzngs

from config import (
    LASTFM_API_KEY,
    LIBRARY_ROOT,
    MB_USER_AGENT,
    METADATA_CACHE_TTL_DAYS,
)
from database import (
    find_artist_id_by_name,
    get_album_meta,
    get_artist_meta,
    get_cached_track,
    get_local_track_mapping,
    get_track_meta,
    get_track_metadata,
    migrate_track_ids,
    save_album_meta,
    save_artist_meta,
    save_track_meta,
    set_track_genres,
)
from genres import normalize_tag, normalize_tags
from library import scan_library
from logger import get_logger

logger = get_logger(__name__)

LASTFM_URL = "https://ws.audioscrobbler.com/2.0/"
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
TAG_RE = re.compile(r"<[^>]+>")
LASTFM_PLACEHOLDER = "2a96cbd8b46e44261e7c7c9b7d1c3d3f"
LASTFM_TIMEOUT = 8
LASTFM_IMAGE_SIZES = {
    "small": 0,
    "medium": 1,
    "large": 2,
    "extralarge": 3,
    "mega": 4,
}
RECORDING_INCLUDES = [
    "artist-credits",
    "releases",
    "isrcs",
    "tags",
    "artist-rels",
    "work-rels",
    "url-rels",
]


def _configure_musicbrainz():
    app, version, contact = "yt-music-downloader", "1.0", None
    match = re.match(r"([^/\s]+)/([^\s(]+)(?:\s*\((.+)\))?", MB_USER_AGENT)
    if match:
        app = match.group(1)
        version = match.group(2)
        contact = match.group(3)
    musicbrainzngs.set_useragent(app, version, contact)
    musicbrainzngs.set_rate_limit(1)


_configure_musicbrainz()


def _is_fresh(row):
    if not row:
        return False
    fetched_at = int(row.get("fetched_at") or 0)
    if not fetched_at:
        return False
    return (time.time() - fetched_at) < METADATA_CACHE_TTL_DAYS * 86400


def _parse_json(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        value = json.loads(text or "")
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def parse_raw(raw_json):
    """Parse a stored raw_json string into a dict."""
    return _parse_json(raw_json, {})


def credits_from_raw(raw_json):
    """Return normalized credits stored in a raw_json payload."""
    data = parse_raw(raw_json)
    credits = data.get("credits")
    if not isinstance(credits, list):
        return []

    result = []
    seen = set()
    for credit in credits:
        if not isinstance(credit, dict):
            continue
        name = str(credit.get("name") or "").strip()
        role = str(credit.get("role") or "").strip()
        if not name:
            continue
        key = (name.casefold(), role.casefold())
        if key in seen:
            continue
        seen.add(key)
        result.append({
            "name": name,
            "role": role,
            "id": str(credit.get("id") or ""),
        })
    return result


def artist_payload(artist_id):
    """Build API metadata fields for a cached artist ID, or None."""
    row = get_artist_meta(artist_id)
    if not row:
        return None

    tags_data = _parse_json(row.get("tags_json"), {})
    if isinstance(tags_data, dict):
        name = str(tags_data.get("name") or "")
        tags = tags_data.get("tags") or []
    else:
        name = ""
        tags = tags_data

    similar = _parse_json(row.get("similar_json"), [])
    if not isinstance(similar, list):
        similar = []

    return {
        "artist_id": artist_id,
        "name": name,
        "bio": row.get("bio") or "",
        "image_url": row.get("image_url") or "",
        "country": row.get("country") or "",
        "area": row.get("area") or "",
        "genres": normalize_tags(tags),
        "similar_artists": [
            item for item in similar if isinstance(item, dict) and item.get("name")
        ],
    }


def _library_tracks():
    tracks = scan_library(str(LIBRARY_ROOT))
    metadata = get_track_metadata()
    local_mapping = get_local_track_mapping()

    for track in tracks:
        relpath = track.get("relpath") or track["id"]
        track["relpath"] = relpath
        meta = metadata.get((
            track["artist"].casefold(),
            track["album"].casefold(),
            track["title"].casefold(),
        ))
        track["track_key"] = (
            meta["id"]
            if meta
            else local_mapping.get(relpath) or f"local:{relpath}"
        )
        if meta:
            track["artist_id"] = meta.get("artist_id")
            track["album_id"] = meta.get("album_id")
    return tracks


def _track_info(track_key, track=None):
    if track is not None:
        info = dict(track)
        info.setdefault("track_key", track_key)
        return info

    if track_key.startswith("local:"):
        relpath = track_key[6:]
        for item in _library_tracks():
            if item.get("relpath") == relpath:
                return item
        return None

    cached = get_cached_track(track_key)
    if cached:
        return cached

    for item in _library_tracks():
        if item.get("track_key") == track_key:
            return item
    return None


def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def _pick_release(recording, album=None):
    releases = recording.get("release-list") or []
    if not releases:
        return {}

    target_album = _norm(album)

    def release_key(release):
        group = release.get("release-group") or {}
        title_match = bool(
            target_album and _norm(release.get("title")) == target_album
        )
        date = group.get("first-release-date") or release.get("date") or ""
        precise = len(date)
        return (0 if title_match else 1, 0 if date else 1, -precise, date)

    return sorted(releases, key=release_key)[0]


def _resolve_release(recording, album=None):
    release = _pick_release(recording, album)
    if not release.get("id"):
        return release
    if release.get("release-group") and release.get("label-info-list"):
        return release

    try:
        details = musicbrainzngs.get_release_by_id(
            release["id"], includes=["release-groups", "labels"]
        ).get("release") or {}
    except Exception as error:
        logger.info(
            "MusicBrainz release lookup failed for %s: %s", release["id"], error
        )
        return release
    return details or release


def _recording_meta(recording, album=None, local_relpath=None, release=None):
    release = release if release is not None else _pick_release(recording, album)
    group = release.get("release-group") or {}

    release_date = (
        group.get("first-release-date")
        or release.get("date")
        or recording.get("first-release-date")
        or ""
    )

    label = ""
    for info in release.get("label-info-list") or []:
        name = (info.get("label") or {}).get("name")
        if name:
            label = name
            break

    country = release.get("country") or ""
    isrc_list = recording.get("isrc-list") or []
    isrc = isrc_list[0] if isrc_list else ""

    credits = []
    seen = set()
    artist_id = ""
    for credit in recording.get("artist-credit") or []:
        if not isinstance(credit, dict):
            continue
        artist = credit.get("artist") or {}
        name = credit.get("name") or artist.get("name")
        if not name:
            continue
        if artist.get("id") and not artist_id:
            artist_id = artist["id"]
        key = (str(name).casefold(), "artist")
        if key not in seen:
            seen.add(key)
            credits.append({
                "name": name,
                "role": "artist",
                "id": artist.get("id") or "",
            })

    for relation_group in recording.get("relation-list") or []:
        for relation in relation_group.get("relation") or []:
            artist = relation.get("artist") or {}
            name = artist.get("name")
            if not name:
                continue
            role = relation.get("type") or "credit"
            key = (name.casefold(), role.casefold())
            if key not in seen:
                seen.add(key)
                credits.append({
                    "name": name,
                    "role": role,
                    "id": artist.get("id") or "",
                })

    album_id = group.get("id") or ""
    raw_payload = {
        "recording": recording,
        "credits": credits,
        "artist_id": artist_id,
        "album_id": album_id,
    }
    if local_relpath:
        raw_payload["local_relpath"] = local_relpath

    data = {
        "release_date": release_date,
        "isrc": isrc,
        "language": recording.get("language") or "",
        "label": label,
        "country": country,
        "raw_json": json.dumps(raw_payload, ensure_ascii=False),
    }
    return data, artist_id, album_id


def _best_recording(result, title, artist, album=None):
    recordings = result.get("recording-list") or []
    target_title = _norm(title)
    target_artist = _norm(artist)
    target_album = _norm(album)

    best = None
    best_score = None

    for recording in recordings:
        rec_title = _norm(recording.get("title"))
        if target_title and rec_title != target_title and target_title not in rec_title:
            continue

        artist_names = []
        for credit in recording.get("artist-credit") or []:
            if isinstance(credit, dict):
                name = credit.get("name") or (credit.get("artist") or {}).get("name")
                if name:
                    artist_names.append(name)
        joined_artists = _norm(" ".join(artist_names))
        artist_match = bool(
            not target_artist
            or (
                joined_artists
                and (
                    target_artist in joined_artists
                    or joined_artists in target_artist
                )
            )
        )
        if target_artist and not artist_match:
            continue

        album_match = False
        if target_album:
            for release in recording.get("release-list") or []:
                if _norm(release.get("title")) == target_album:
                    album_match = True
                    break

        try:
            score = float(recording.get("score") or recording.get("ext:score") or 0)
        except (TypeError, ValueError):
            score = 0.0

        ranking = (
            1 if rec_title == target_title else 0,
            1 if album_match else 0,
            1 if artist_match else 0,
            score,
        )
        if best_score is None or ranking > best_score:
            best_score = ranking
            best = recording

    return best


def _lastfm(method, **params):
    if not LASTFM_API_KEY:
        return {}

    params.update({
        "method": method,
        "api_key": LASTFM_API_KEY,
        "format": "json",
        "autocorrect": 1,
    })
    url = f"{LASTFM_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": MB_USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=LASTFM_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        logger.warning("Last.fm %s failed: %s", method, error)
        return {}

    if not isinstance(data, dict):
        return {}
    if data.get("error"):
        logger.info(
            "Last.fm %s returned error %s: %s",
            method,
            data.get("error"),
            data.get("message"),
        )
        return {}
    return data


def _clean_text(value, limit=None):
    text = html.unescape(TAG_RE.sub("", str(value or ""))).strip()
    if not text:
        return ""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"\s*Read more on Last\.fm\.?\s*$", "", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip() + "…"
    return text


def _lastfm_image(images):
    candidates = []
    for index, image in enumerate(images or []):
        if not isinstance(image, dict):
            continue
        url = image.get("#text") or image.get("url") or ""
        if not url or LASTFM_PLACEHOLDER in url:
            continue
        size = LASTFM_IMAGE_SIZES.get(str(image.get("size") or "").lower(), index)
        candidates.append((size, index, url))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[-1][2]


def _genre_items(sources):
    items = {}
    for source, tags in sources:
        for tag in tags or []:
            if isinstance(tag, dict):
                raw_name = tag.get("name")
                try:
                    count = float(tag.get("count") or 1)
                except (TypeError, ValueError):
                    count = 1.0
            else:
                raw_name = tag
                count = 1.0
            name = normalize_tag(raw_name)
            if not name:
                continue
            weight = max(0.1, min(1.0, count / 100.0))
            key = (name, source)
            if key not in items or weight > items[key]["weight"]:
                items[key] = {
                    "name": name,
                    "source": source,
                    "weight": weight,
                }
    return list(items.values())


def _lastfm_artist_tags(name):
    if not LASTFM_API_KEY or not name:
        return []
    data = _lastfm("artist.getTopTags", artist=name)
    return (data.get("toptags") or {}).get("tag") or []


def _lastfm_track_tags(artist, title):
    if not LASTFM_API_KEY or not artist or not title:
        return []
    data = _lastfm("track.getTopTags", artist=artist, track=title)
    return (data.get("toptags") or {}).get("tag") or []


def resolve_artist_id(value):
    """Return an MBID for a UUID or artist name, or an empty string."""
    value = str(value or "").strip()
    if not value:
        return ""
    if UUID_RE.match(value):
        return value

    cached = find_artist_id_by_name(value)
    if cached:
        return cached

    try:
        result = musicbrainzngs.search_artists(artist=value, limit=5)
    except Exception as error:
        logger.warning("MusicBrainz artist search failed for %s: %s", value, error)
        return ""

    target = value.casefold()
    artists = result.get("artist-list") or []
    for artist in artists:
        if str(artist.get("name") or "").casefold() == target:
            return artist.get("id") or ""
    if artists:
        return artists[0].get("id") or ""
    return ""


def _enrich_related(raw, force=False):
    artist_id = raw.get("artist_id") if isinstance(raw, dict) else ""
    album_id = raw.get("album_id") if isinstance(raw, dict) else ""
    if artist_id:
        try:
            enrich_artist(artist_id, force=force)
        except Exception as error:
            logger.warning("Artist enrichment failed for %s: %s", artist_id, error)
    if album_id:
        try:
            enrich_album(album_id, force=force)
        except Exception as error:
            logger.warning("Album enrichment failed for %s: %s", album_id, error)


def enrich_artist(artist_id, force=False):
    """Fetch and cache MusicBrainz + Last.fm artist metadata."""
    artist_id = resolve_artist_id(artist_id)
    if not artist_id:
        return {"artist_id": "", "status": "missing"}

    cached = get_artist_meta(artist_id)
    if cached and _is_fresh(cached) and not force:
        return {"artist_id": artist_id, "status": "cached"}

    try:
        artist = musicbrainzngs.get_artist_by_id(
            artist_id, includes=["tags", "url-rels"]
        ).get("artist") or {}
    except Exception as error:
        logger.warning("MusicBrainz artist lookup failed for %s: %s", artist_id, error)
        return {"artist_id": artist_id, "status": "error"}

    if not artist:
        save_artist_meta(artist_id, {}, negative=True)
        return {"artist_id": artist_id, "status": "negative"}

    name = artist.get("name") or ""
    mb_tags = artist.get("tag-list") or []
    lf_info = _lastfm("artist.getInfo", artist=name) if name else {}
    lf_artist = lf_info.get("artist") or {}
    lf_tags = _lastfm_artist_tags(name)

    bio = _clean_text((lf_artist.get("bio") or {}).get("summary"), limit=1200)
    image_url = _lastfm_image(lf_artist.get("image"))

    similar = []
    seen_similar = set()
    for item in (lf_artist.get("similar") or {}).get("artist") or []:
        if not isinstance(item, dict):
            continue
        similar_name = str(item.get("name") or "").strip()
        if not similar_name or similar_name.casefold() in seen_similar:
            continue
        seen_similar.add(similar_name.casefold())
        similar.append({
            "name": similar_name,
            "id": str(item.get("mbid") or ""),
            "url": str(item.get("url") or ""),
        })
        if len(similar) >= 12:
            break

    tags = normalize_tags(mb_tags + lf_tags)
    tags_payload = {"name": name, "tags": tags}
    negative = not any((bio, image_url, tags, similar))

    save_artist_meta(
        artist_id,
        {
            "bio": bio,
            "image_url": image_url,
            "country": artist.get("country") or "",
            "area": (
                artist.get("area").get("name")
                if isinstance(artist.get("area"), dict)
                else artist.get("area") or ""
            ),
            "tags_json": json.dumps(tags_payload, ensure_ascii=False),
            "similar_json": json.dumps(similar, ensure_ascii=False),
        },
        negative=negative,
    )
    return {"artist_id": artist_id, "status": "negative" if negative else "enriched"}


def enrich_album(album_id, force=False):
    """Fetch and cache MusicBrainz release-group metadata."""
    album_id = str(album_id or "").strip()
    if not album_id or not UUID_RE.match(album_id):
        return {"album_id": album_id, "status": "missing"}

    cached = get_album_meta(album_id)
    if cached and _is_fresh(cached) and not force:
        return {"album_id": album_id, "status": "cached"}

    try:
        group = musicbrainzngs.get_release_group_by_id(
            album_id, includes=["tags"]
        ).get("release-group") or {}
    except Exception as error:
        logger.warning("MusicBrainz album lookup failed for %s: %s", album_id, error)
        return {"album_id": album_id, "status": "error"}

    if not group:
        save_album_meta(album_id, {}, negative=True)
        return {"album_id": album_id, "status": "negative"}

    release_date = group.get("first-release-date") or ""
    label = ""
    country = ""

    try:
        releases = musicbrainzngs.browse_releases(
            release_group=album_id,
            includes=["labels"],
            limit=10,
        ).get("release-list") or []
    except Exception as error:
        logger.warning("MusicBrainz releases lookup failed for %s: %s", album_id, error)
        releases = []

    chosen = None
    for release in sorted(
        releases, key=lambda item: item.get("date") or "9999"
    ):
        if not chosen:
            chosen = release
        if release.get("label-info-list"):
            chosen = release
            break

    if chosen:
        release_date = release_date or chosen.get("date") or ""
        country = chosen.get("country") or ""
        for info in chosen.get("label-info-list") or []:
            name = (info.get("label") or {}).get("name")
            if name:
                label = name
                break

    tags = normalize_tags(group.get("tag-list") or [])
    tags_payload = {"name": group.get("title") or "", "tags": tags}
    negative = not any((release_date, label, country, tags))

    save_album_meta(
        album_id,
        {
            "release_date": release_date,
            "label": label,
            "country": country,
            "tags_json": json.dumps(tags_payload, ensure_ascii=False),
        },
        negative=negative,
    )
    return {"album_id": album_id, "status": "negative" if negative else "enriched"}


def enrich_track(track_key, track=None, include_related=True, force=False):
    """Fetch and cache track metadata; migrate local keys to MBIDs."""
    if not track_key:
        return {"track_key": "", "status": "missing"}

    requested_local_relpath = track_key[6:] if track_key.startswith("local:") else None
    if requested_local_relpath:
        mapped = get_local_track_mapping().get(requested_local_relpath)
        if mapped:
            track_key = mapped

    cached = get_track_meta(track_key)
    cached_local_relpath = parse_raw((cached or {}).get("raw_json")).get("local_relpath")
    if cached and _is_fresh(cached) and not force:
        if include_related:
            _enrich_related(parse_raw(cached.get("raw_json")), force=force)
        return {"track_key": track_key, "status": "cached", "migrated": False}

    is_local = track_key.startswith("local:")
    info = _track_info(track_key, track)
    if is_local and not info:
        save_track_meta(track_key, {}, negative=True)
        return {"track_key": track_key, "status": "missing", "migrated": False}

    recording = None
    mbid = "" if is_local else track_key

    if mbid:
        try:
            recording = musicbrainzngs.get_recording_by_id(
                mbid, includes=RECORDING_INCLUDES
            ).get("recording")
        except Exception as error:
            logger.info("MusicBrainz recording lookup failed for %s: %s", mbid, error)

    if not recording and info:
        album = info.get("album") or ""
        try:
            result = musicbrainzngs.search_recordings(
                recording=info.get("title") or "",
                artist=info.get("artist") or "",
                release=album,
                limit=5,
            )
        except Exception as error:
            logger.warning(
                "MusicBrainz recording search failed for %s — %s: %s",
                info.get("artist"),
                info.get("title"),
                error,
            )
            return {"track_key": track_key, "status": "error", "migrated": False}

        best = _best_recording(
            result,
            info.get("title") or "",
            info.get("artist") or "",
            album,
        )
        if best and best.get("id"):
            mbid = best["id"]
            try:
                recording = musicbrainzngs.get_recording_by_id(
                    mbid, includes=RECORDING_INCLUDES
                ).get("recording")
            except Exception as error:
                logger.warning(
                    "MusicBrainz recording lookup failed for %s: %s", mbid, error
                )
                recording = best

    if not recording:
        save_track_meta(track_key, {}, negative=True)
        return {"track_key": track_key, "status": "negative", "migrated": False}

    mbid = mbid or recording.get("id") or track_key
    local_relpath = (
        requested_local_relpath
        or (track_key[6:] if is_local else None)
        or cached_local_relpath
    )
    info = info or {}
    release = _resolve_release(recording, info.get("album"))
    data, artist_id, album_id = _recording_meta(
        recording,
        album=info.get("album"),
        local_relpath=local_relpath,
        release=release,
    )
    save_track_meta(mbid, data, source="musicbrainz")

    artist_name = (info or {}).get("artist") or ""
    if not artist_name:
        for credit in recording.get("artist-credit") or []:
            if isinstance(credit, dict):
                artist_name = (
                    credit.get("name") or (credit.get("artist") or {}).get("name") or ""
                )
                if artist_name:
                    break
    title = (info or {}).get("title") or recording.get("title") or ""

    genre_items = _genre_items([
        ("musicbrainz", recording.get("tag-list") or []),
        ("lastfm", _lastfm_track_tags(artist_name, title)),
    ])
    set_track_genres(mbid, genre_items)

    migrated = False
    if is_local and mbid != track_key:
        changed = migrate_track_ids({track_key: mbid})
        migrated = True
        logger.info(
            "Migrated local track key %s -> %s (%d references)",
            track_key,
            mbid,
            changed,
        )

    if include_related:
        _enrich_related(
            {"artist_id": artist_id, "album_id": album_id}, force=force
        )

    return {"track_key": mbid, "status": "enriched", "migrated": migrated}


def _empty_report():
    return {
        "tracks": {"enriched": 0, "skipped": 0, "errors": 0, "migrated": 0},
        "artists": {"enriched": 0, "skipped": 0, "errors": 0},
        "albums": {"enriched": 0, "skipped": 0, "errors": 0},
    }


def enrich_backfill(limit=None):
    """Enrich missing or stale metadata for library tracks and related entities."""
    report = _empty_report()
    tracks = _library_tracks()
    if limit:
        tracks = tracks[: int(limit)]

    artist_ids = set()
    album_ids = set()
    final_keys = set()

    for track in tracks:
        try:
            result = enrich_track(
                track["track_key"], track=track, include_related=False
            )
        except Exception as error:
            logger.warning(
                "Track enrichment failed for %s: %s", track.get("track_key"), error
            )
            report["tracks"]["errors"] += 1
            continue

        status = result.get("status")
        if status == "enriched":
            report["tracks"]["enriched"] += 1
            if result.get("migrated"):
                report["tracks"]["migrated"] += 1
        elif status == "error":
            report["tracks"]["errors"] += 1
        else:
            report["tracks"]["skipped"] += 1

        if result.get("track_key"):
            final_keys.add(result["track_key"])

    for key in final_keys:
        row = get_track_meta(key)
        raw = parse_raw((row or {}).get("raw_json"))
        if raw.get("artist_id"):
            artist_ids.add(raw["artist_id"])
        if raw.get("album_id"):
            album_ids.add(raw["album_id"])

    for artist_id in sorted(artist_ids):
        try:
            result = enrich_artist(artist_id)
            status = result.get("status")
            if status == "enriched":
                report["artists"]["enriched"] += 1
            elif status == "error":
                report["artists"]["errors"] += 1
            else:
                report["artists"]["skipped"] += 1
        except Exception as error:
            logger.warning("Artist enrichment failed for %s: %s", artist_id, error)
            report["artists"]["errors"] += 1

    for album_id in sorted(album_ids):
        try:
            result = enrich_album(album_id)
            status = result.get("status")
            if status == "enriched":
                report["albums"]["enriched"] += 1
            elif status == "error":
                report["albums"]["errors"] += 1
            else:
                report["albums"]["skipped"] += 1
        except Exception as error:
            logger.warning("Album enrichment failed for %s: %s", album_id, error)
            report["albums"]["errors"] += 1

    return report


if __name__ == "__main__":
    assert _norm("Hip-Hop!") == "hip hop"
    assert credits_from_raw(json.dumps({
        "credits": [
            {"name": "Adele", "role": "artist"},
            {"name": "Adele", "role": "artist"},
            {"name": "Paul Epworth", "role": "producer"},
        ]
    })) == [
        {"name": "Adele", "role": "artist", "id": ""},
        {"name": "Paul Epworth", "role": "producer", "id": ""},
    ]
    recording = {
        "id": "rec-1",
        "title": "Hello",
        "artist-credit": [
            {"name": "Adele", "artist": {"id": "artist-1", "name": "Adele"}},
        ],
        "isrc-list": ["GBBKS1500214"],
        "tag-list": [{"name": "soul", "count": 3}, {"name": "seen live"}],
        "release-list": [
            {
                "title": "25",
                "date": "2015-11-20",
                "country": "GB",
                "label-info-list": [{"label": {"name": "XL Recordings"}}],
                "release-group": {
                    "id": "rg-1",
                    "title": "25",
                    "first-release-date": "2015-11-20",
                },
            },
            {
                "title": "Other",
                "date": "2016",
                "release-group": {"id": "rg-2", "first-release-date": "2016"},
            },
        ],
    }
    data, artist_id, album_id = _recording_meta(
        recording, album="25", local_relpath="Adele/25/Hello.mp3"
    )
    assert data["label"] == "XL Recordings"
    assert data["country"] == "GB"
    assert data["isrc"] == "GBBKS1500214"
    assert data["release_date"] == "2015-11-20"
    assert artist_id == "artist-1" and album_id == "rg-1"
    assert parse_raw(data["raw_json"])["local_relpath"] == "Adele/25/Hello.mp3"
    result = {"recording-list": [recording]}
    assert _best_recording(result, "Hello", "Adele", "25")["id"] == "rec-1"
    assert _best_recording(result, "Hello", "Someone Else", "25") is None
    assert _genre_items([("musicbrainz", [{"name": "soul", "count": 10}])]) == [
        {"name": "Soul", "source": "musicbrainz", "weight": 0.1}
    ]
    print("metadata self-check OK")
