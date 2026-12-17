"""Settings for the yt-music-downloader backend.

Precedence: CLI flags (handled by the entry points) > environment variables
> api/config.toml (or LTA_CONFIG) > defaults. Relative paths resolve from the
repo root.
"""

import copy
import os
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib

API_DIR = Path(__file__).resolve().parent
ROOT_DIR = API_DIR.parent

DEFAULTS = {
    "server": {
        "host": "127.0.0.1",
        "port": 8000,
        "cors_origins": [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
    },
    "paths": {
        "staging_dir": (
            str(Path.home() / "Music" / "LinkThatArtist")
            if getattr(sys, "frozen", False)
            else "downloads"
        ),
        "library_dir": "",
        "db_path": "library.db",
        "logs_dir": "logs",
    },
    "library": {
        "copy_to_library": False,
        "delete_staging_after_copy": False,
        "copy_existing": "skip",
    },
    "lyrics": {
        "provider": "lrclib",
        "user_agent": "LinkThatArtist/1.0 (+https://gitea.home.arpa/MyLearningCurve/LinkThatArtist)",
        "timeout": 8,
    },
    "metadata": {
        "mb_user_agent": "LinkThatArtist/1.0 (+https://gitea.home.arpa/MyLearningCurve/LinkThatArtist)",
        "lastfm_api_key": "",
        "cache_ttl_days": 30,
        "enrich_batch": 20,
    },
}


def _resolve(value):
    path = Path(str(value)).expanduser()
    return path.resolve() if path.is_absolute() else (ROOT_DIR / path).resolve()


def _read_file():
    path = _resolve(os.environ.get("LTA_CONFIG") or API_DIR / "config.toml")

    if not path.is_file():
        return {}

    with path.open("rb") as handle:
        return tomllib.load(handle)


def _merge(base, override):
    for section, values in override.items():
        if isinstance(values, dict) and isinstance(base.get(section), dict):
            base[section].update(values)
        else:
            base[section] = values
    return base


def _bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _load():
    settings = _merge(copy.deepcopy(DEFAULTS), _read_file())
    server = settings["server"]
    paths = settings["paths"]
    library = settings["library"]
    lyrics = settings["lyrics"]
    metadata = settings["metadata"]

    staging = (
        os.environ.get("LTA_STAGING_DIR")
        or os.environ.get("LTA_DOWNLOAD_ROOT")
        or paths.get("staging_dir")
    )
    library_dir = os.environ.get("LTA_LIBRARY_DIR") or paths.get("library_dir", "")
    db_path = os.environ.get("LTA_DB_PATH") or paths.get("db_path")
    logs_dir = os.environ.get("LTA_LOGS_DIR") or paths.get("logs_dir")

    if "LTA_COPY_TO_LIBRARY" in os.environ:
        library["copy_to_library"] = os.environ["LTA_COPY_TO_LIBRARY"]

    origins = os.environ.get("LTA_CORS_ORIGINS", server.get("cors_origins"))
    if isinstance(origins, str):
        origins = origins.split(",")

    copy_existing = str(library.get("copy_existing") or "skip").lower()
    if copy_existing not in ("skip", "overwrite"):
        copy_existing = "skip"

    provider = str(
        os.environ.get("LTA_LYRICS_PROVIDER") or lyrics.get("provider") or "lrclib"
    ).strip().lower()
    user_agent = str(
        os.environ.get("LTA_LYRICS_USER_AGENT")
        or lyrics.get("user_agent")
        or "LinkThatArtist/1.0"
    )
    try:
        timeout = float(
            os.environ.get("LTA_LYRICS_TIMEOUT") or lyrics.get("timeout") or 8
        )
    except (TypeError, ValueError):
        timeout = 8.0
    if timeout <= 0:
        timeout = 8.0

    mb_user_agent = str(
        os.environ.get("LTA_MB_USER_AGENT")
        or metadata.get("mb_user_agent")
        or "LinkThatArtist/1.0"
    ).strip() or "LinkThatArtist/1.0"
    lastfm_api_key = str(
        os.environ.get("LTA_LASTFM_API_KEY")
        or metadata.get("lastfm_api_key")
        or ""
    ).strip()
    try:
        cache_ttl_days = float(
            os.environ.get("LTA_METADATA_CACHE_TTL_DAYS")
            or metadata.get("cache_ttl_days")
            or 30
        )
    except (TypeError, ValueError):
        cache_ttl_days = 30.0
    if cache_ttl_days <= 0:
        cache_ttl_days = 30.0
    try:
        enrich_batch = int(
            os.environ.get("LTA_ENRICH_BATCH")
            or metadata.get("enrich_batch")
            or 20
        )
    except (TypeError, ValueError):
        enrich_batch = 20
    if enrich_batch <= 0:
        enrich_batch = 20

    return {
        "lyrics": {
            "provider": provider or "lrclib",
            "user_agent": user_agent,
            "timeout": timeout,
        },
        "metadata": {
            "mb_user_agent": mb_user_agent,
            "lastfm_api_key": lastfm_api_key,
            "cache_ttl_days": cache_ttl_days,
            "enrich_batch": enrich_batch,
        },
        "server": {
            "host": str(server.get("host") or "127.0.0.1"),
            "port": int(server.get("port") or 8000),
            "cors_origins": [str(o).strip() for o in origins if str(o).strip()],
        },
        "paths": {
            "staging_dir": _resolve(staging),
            "library_dir": _resolve(library_dir) if str(library_dir).strip() else None,
            "db_path": _resolve(db_path),
            "logs_dir": _resolve(logs_dir),
        },
        "library": {
            "copy_to_library": _bool(library.get("copy_to_library")),
            "delete_staging_after_copy": _bool(library.get("delete_staging_after_copy")),
            "copy_existing": copy_existing,
        },
    }


SETTINGS = _load()
STAGING_DIR = SETTINGS["paths"]["staging_dir"]
LIBRARY_DIR = SETTINGS["paths"]["library_dir"]
LIBRARY_ROOT = LIBRARY_DIR or STAGING_DIR
DB_PATH = SETTINGS["paths"]["db_path"]
LOGS_DIR = SETTINGS["paths"]["logs_dir"]
SERVER_HOST = SETTINGS["server"]["host"]
SERVER_PORT = SETTINGS["server"]["port"]
CORS_ORIGINS = SETTINGS["server"]["cors_origins"]
COPY_TO_LIBRARY = SETTINGS["library"]["copy_to_library"]
DELETE_STAGING_AFTER_COPY = SETTINGS["library"]["delete_staging_after_copy"]
COPY_EXISTING = SETTINGS["library"]["copy_existing"]
LYRICS_PROVIDER = SETTINGS["lyrics"]["provider"]
LYRICS_USER_AGENT = SETTINGS["lyrics"]["user_agent"]
LYRICS_TIMEOUT = SETTINGS["lyrics"]["timeout"]
MB_USER_AGENT = SETTINGS["metadata"]["mb_user_agent"]
LASTFM_API_KEY = SETTINGS["metadata"]["lastfm_api_key"]
METADATA_CACHE_TTL_DAYS = SETTINGS["metadata"]["cache_ttl_days"]
ENRICH_BATCH = SETTINGS["metadata"]["enrich_batch"]


if __name__ == "__main__":
    assert STAGING_DIR.is_absolute()
    assert DB_PATH.is_absolute()
    assert LOGS_DIR.is_absolute()
    assert LIBRARY_ROOT == (LIBRARY_DIR or STAGING_DIR)
    assert SERVER_PORT > 0 and CORS_ORIGINS
    assert COPY_EXISTING in ("skip", "overwrite")
    assert LYRICS_PROVIDER and LYRICS_USER_AGENT and LYRICS_TIMEOUT > 0
    assert MB_USER_AGENT and METADATA_CACHE_TTL_DAYS > 0 and ENRICH_BATCH > 0
    print(
        "config self-check OK "
        f"(staging={STAGING_DIR}, library={LIBRARY_ROOT}, "
        f"db={DB_PATH}, logs={LOGS_DIR}, lyrics={LYRICS_PROVIDER}, "
        f"lastfm={'configured' if LASTFM_API_KEY else 'disabled'})"
    )
