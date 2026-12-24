"""Parse newline-separated video and playlist URLs for batch import."""
from urllib.parse import urlparse

from core.validators import is_playlist_url, is_valid_youtube_url


def parse_batch(text):
    valid = []
    errors = []
    for number, raw in enumerate(text.splitlines(), 1):
        url = raw.strip()
        if not url:
            continue
        if not is_valid_youtube_url(url):
            errors.append((number, url))
            continue
        parsed = urlparse(url if '://' in url else 'https://' + url)
        playlist = parsed.path.rstrip('/') == '/playlist' and is_playlist_url(url)
        valid.append((url, playlist))
    return valid, errors
