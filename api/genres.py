"""Canonical genre normalization for MusicBrainz and Last.fm tags."""

import re

IGNORED_TAGS = {
    "seen live",
    "favorites",
    "favourites",
    "favorite",
    "favourite",
    "owned",
    "want",
    "wishlist",
    "love",
    "loved",
    "awesome",
    "beautiful",
    "good",
    "great",
    "best",
    "male vocalists",
    "female vocalists",
    "british",
    "american",
    "english",
    "usa",
    "uk",
    "vinyl",
    "cd",
    "mp3",
    "flac",
    "digital",
    "00s",
    "10s",
    "20s",
    "60s",
    "70s",
    "80s",
    "90s",
}

GENRE_ALIASES = {
    "hip hop": "Hip-Hop",
    "hip-hop": "Hip-Hop",
    "rap": "Hip-Hop",
    "r&b": "R&B",
    "rnb": "R&B",
    "rhythm and blues": "R&B",
    "drum and bass": "Drum and Bass",
    "dnb": "Drum and Bass",
    "d&b": "Drum and Bass",
    "lo-fi": "Lo-Fi",
    "lofi": "Lo-Fi",
    "k-pop": "K-Pop",
    "kpop": "K-Pop",
    "j-pop": "J-Pop",
    "jpop": "J-Pop",
    "electro": "Electronic",
    "electronica": "Electronic",
    "edm": "Electronic",
    "dance": "Dance",
    "alt rock": "Alternative Rock",
    "alternative": "Alternative Rock",
    "alt-rock": "Alternative Rock",
    "indie": "Indie",
    "indie rock": "Indie Rock",
    "classic rock": "Classic Rock",
    "hard rock": "Hard Rock",
    "heavy metal": "Metal",
    "punk rock": "Punk",
    "post-punk": "Post-Punk",
    "shoegaze": "Shoegaze",
    "trip hop": "Trip-Hop",
    "trip-hop": "Trip-Hop",
    "neo soul": "Neo-Soul",
    "neo-soul": "Neo-Soul",
    "new wave": "New Wave",
    "synth pop": "Synthpop",
    "synth-pop": "Synthpop",
    "synthpop": "Synthpop",
    "chillout": "Chillout",
    "chill out": "Chillout",
    "soundtrack": "Soundtrack",
    "film score": "Soundtrack",
    "video game music": "Soundtrack",
    "musical": "Musical",
    "spoken word": "Spoken Word",
    "world": "World",
    "latin": "Latin",
    "reggaeton": "Reggaeton",
    "afrobeat": "Afrobeat",
    "bluegrass": "Bluegrass",
    "country": "Country",
    "folk": "Folk",
    "singer-songwriter": "Folk",
    "singer songwriter": "Folk",
    "ambient": "Ambient",
    "downtempo": "Downtempo",
    "house": "House",
    "techno": "Techno",
    "trance": "Trance",
    "dubstep": "Dubstep",
    "garage": "Garage",
    "grime": "Grime",
    "drill": "Drill",
    "uk drill": "Drill",
    "trap": "Trap",
    "jazz": "Jazz",
    "smooth jazz": "Jazz",
    "blues": "Blues",
    "soul": "Soul",
    "funk": "Funk",
    "disco": "Disco",
    "classical": "Classical",
    "opera": "Opera",
    "baroque": "Baroque",
    "reggae": "Reggae",
    "ska": "Ska",
    "rock": "Rock",
    "pop": "Pop",
    "metal": "Metal",
    "punk": "Punk",
    "indie pop": "Indie Pop",
    "dream pop": "Dream Pop",
    "psychedelic": "Psychedelic",
    "psychedelic rock": "Psychedelic Rock",
    "progressive rock": "Progressive Rock",
    "prog rock": "Progressive Rock",
    "post-rock": "Post-Rock",
    "emo": "Emo",
    "grunge": "Grunge",
    "gospel": "Gospel",
}


def normalize_tag(tag):
    """Return a canonical genre name, or None for non-genre tags."""
    value = str(tag or "").strip().casefold()
    value = " ".join(value.split())

    if not value or value in IGNORED_TAGS:
        return None
    if re.fullmatch(r"(19|20)\d0s", value):
        return None

    if value in GENRE_ALIASES:
        return GENRE_ALIASES[value]

    # A tag containing a known genre is usually a sub-genre ("west coast rap").
    for alias in sorted(GENRE_ALIASES, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", value):
            return GENRE_ALIASES[alias]

    return value.title()


def normalize_tags(tags):
    """Normalize an iterable of tag names or {name, ...} dicts."""
    result = []
    seen = set()

    for tag in tags or []:
        name = tag.get("name") if isinstance(tag, dict) else tag
        genre = normalize_tag(name)
        if genre and genre.casefold() not in seen:
            seen.add(genre.casefold())
            result.append(genre)

    return result


if __name__ == "__main__":
    assert normalize_tag("hip hop") == "Hip-Hop"
    assert normalize_tag("Rap") == "Hip-Hop"
    assert normalize_tag("r&b") == "R&B"
    assert normalize_tag("seen live") is None
    assert normalize_tag("  ") is None
    assert normalize_tags(["rap", "Rap", "jazz", "owned"]) == ["Hip-Hop", "Jazz"]
    assert normalize_tags([{"name": "trip hop"}, {"name": "shoegaze"}]) == [
        "Trip-Hop",
        "Shoegaze",
    ]
    print("genres self-check OK")
