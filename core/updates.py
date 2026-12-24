"""Non-blocking callers can check GitHub's latest stable release."""

import json
import re
import tomllib
from importlib.metadata import version
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

RELEASES_URL = "https://github.com/HongLYe/youtube-downloader/releases/latest"
API_URL = "https://api.github.com/repos/HongLYe/youtube-downloader/releases/latest"
_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def current_version() -> str:
    project_file = Path(__file__).resolve().parent.parent / "pyproject.toml"
    if not project_file.is_file():
        return version("youtube-audio-downloader")
    with project_file.open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


def latest_stable_version(current: str, tag: str) -> str | None:
    local = _VERSION.fullmatch(current)
    remote = _VERSION.fullmatch(tag.removeprefix("v")) if tag.startswith("v") else None
    if not local or not remote:
        return None
    if tuple(map(int, remote.groups())) > tuple(map(int, local.groups())):
        return remote.group()
    return None


def should_check_for_updates(enabled: bool, last_check: object, now: float) -> bool:
    if not enabled:
        return False
    if not isinstance(last_check, (int, float)) or last_check > now:
        return True
    return now - last_check >= 86400


def fetch_latest_tag() -> str | None:
    request = Request(API_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": "youtube-audio-downloader"})
    try:
        with urlopen(request, timeout=8) as response:
            release = json.loads(response.read(65536))
        tag = release.get("tag_name")
        return tag if isinstance(tag, str) and not release.get("prerelease") else None
    except (URLError, TimeoutError, OSError, ValueError, AttributeError):
        return None
