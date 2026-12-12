import re

def normalize(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

def safe_filename(s, max_length=120):
    name = re.sub(r'[\\/*?:"<>|%]', "", s).strip().rstrip(".")
    return name[:max_length].rstrip() or "unnamed"

if __name__ == "__main__":
    assert normalize("Héllo, World!") == "hlloworld"
    assert safe_filename('AC/DC: Back in Black?') == "ACDC Back in Black"
    assert safe_filename("100% Hits") == "100 Hits"
    assert safe_filename("...") == "unnamed"
    print("stringEdit ok")
