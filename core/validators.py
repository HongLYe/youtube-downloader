"""URL validation and playlist URL manipulation functions."""
import re
from urllib.parse import parse_qs, urlparse

# Precompiled regex patterns for performance
_PLAYLIST_ID_RE = re.compile(r'[?&]list=([A-Za-z0-9_-]+)')
_PLAYLIST_PAGE_RE = re.compile(
    r'(https?://)?((www|music)\.)?youtube\.com/playlist\?list=[A-Za-z0-9_-]+'
)
_VIDEO_URL_RE = re.compile(
    r'(https?:\/\/)?((www|m)\.)?'
    r'(youtube|youtu|youtube-nocookie|music\.youtube)\.(com|be)/'
    r'(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})'
)


def extract_playlist_id(url):
    """Extract the playlist ID from a YouTube URL."""
    if not url:
        return None
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if parsed.scheme not in ("http", "https") or parsed.hostname not in {
        "youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"
    }:
        return None
    values = parse_qs(parsed.query).get("list", [])
    return values[0] if values and re.fullmatch(r"[A-Za-z0-9_-]+", values[0]) else None


def normalize_playlist_url(url):
    """Normalize a playlist URL to standard format."""
    if not url:
        return url
    playlist_id = extract_playlist_id(url)
    if playlist_id:
        if playlist_id.startswith('RD') and parse_qs(urlparse(url).query).get('v'):
            return url
        if re.fullmatch(r'RD[A-Za-z0-9_-]{11}', playlist_id):
            return f"https://www.youtube.com/watch?v={playlist_id[2:]}&list={playlist_id}"
        return f"https://www.youtube.com/playlist?list={playlist_id}"
    if _PLAYLIST_PAGE_RE.search(url):
        return url
    return url


def is_playlist_url(url):
    """Check if the URL is a YouTube playlist."""
    if not url:
        return False
    return bool(extract_playlist_id(url))


def is_valid_youtube_url(url):
    """Validate if the URL is a valid YouTube video or playlist URL."""
    if not url:
        return False
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if parsed.scheme not in ("http", "https") or parsed.hostname not in {
        "youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com",
        "youtu.be", "www.youtu.be", "youtube-nocookie.com", "www.youtube-nocookie.com",
    }:
        return False
    return bool(_VIDEO_URL_RE.match(url) or extract_playlist_id(url))


def clean_url(url):
    """Strip whitespace from URL."""
    return (url or "").strip()
