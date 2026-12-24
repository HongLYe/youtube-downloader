"""Find existing downloaded videos by their YouTube video ID."""
import os
import re
from urllib.parse import parse_qs, urlparse

from core.validators import is_valid_youtube_url


def video_id(url):
    if not isinstance(url, str) or not is_valid_youtube_url(url):
        return None
    parsed = urlparse(url if '://' in url else 'https://' + url)
    parts = parsed.path.strip('/').split('/')
    if parsed.hostname in ('youtu.be', 'www.youtu.be'):
        candidate = parts[0]
    elif parsed.path == '/watch':
        candidate = (parse_qs(parsed.query).get('v') or [''])[0]
    elif len(parts) == 2 and parts[0] in ('shorts', 'embed', 'v', 'live'):
        candidate = parts[1]
    else:
        return None
    return candidate if re.fullmatch(r'[A-Za-z0-9_-]{11}', candidate) else None


def find_duplicate(url, history):
    target = video_id(url)
    if target is None:
        return None
    for entry in history:
        if not isinstance(entry, dict):
            continue
        path = entry.get('file_path')
        if isinstance(path, str) and os.path.isfile(path) and video_id(entry.get('url')) == target:
            return entry
    return None
