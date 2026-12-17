import re

from logger import get_logger

logger = get_logger(__name__)

def normalize(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

VERSION_KEYWORDS = ("remix", "mix", "edit", "version", "dub", "live", "acoustic", "instrumental", "remaster", "demo", "refix", "rework", "bootleg", "mashup")

def base_title(s):
    def strip_version(match):
        if any(k in match.group(1).lower() for k in VERSION_KEYWORDS):
            return ""
        return match.group(0)

    return normalize(re.sub(r"[\(\[]([^)\]]*)[\)\]]", strip_version, s))

def safe_filename(s, max_length=120):
    name = re.sub(r'[\\/*?:"<>|%]', "", s).strip().rstrip(".")
    return name[:max_length].rstrip() or "unnamed"

if __name__ == "__main__":
    assert normalize("Héllo, World!") == "hlloworld"
    assert base_title("Hometown Glory (single version)") == "hometownglory"
    assert base_title("Song (Part 2)") == "songpart2"
    assert base_title("Song [Live]") == "song"
    assert base_title("Rolling In The Deep (Benny Royal ReFix)") == "rollinginthedeep"
    assert safe_filename('AC/DC: Back in Black?') == "ACDC Back in Black"
    assert safe_filename("100% Hits") == "100 Hits"
    assert safe_filename("...") == "unnamed"
    logger.info("stringEdit ok")
