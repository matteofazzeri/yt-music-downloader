import re

def normalize(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

def safe_filename(s):
    return re.sub(r'[\\/*?:"<>|]', "", s)