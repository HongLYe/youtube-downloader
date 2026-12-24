"""Optional subtitle choices are passed through to yt-dlp."""

import pytest

from core.subtitles import parse_subtitle_languages


def test_subtitle_language_list_is_trimmed_and_deduplicated():
    assert parse_subtitle_languages("en, fr, en-US, en") == ["en", "fr", "en-US"]


@pytest.mark.parametrize("value", ["", "en,,fr", "en/../fr", "en.*"])
def test_invalid_subtitle_languages_are_rejected(value):
    with pytest.raises(ValueError):
        parse_subtitle_languages(value)


def test_subtitles_are_optional_in_yt_dlp_options(tmp_path):
    from core.downloader import YouTubeAudioDownloader

    downloader = YouTubeAudioDownloader(output_dir=str(tmp_path), state_dir=str(tmp_path / "state"))
    default = downloader._build_download_options("%(id)s.%(ext)s", "m4a", {})
    assert not default.get("writesubtitles")
    configured = downloader._build_download_options("%(id)s.%(ext)s", "m4a", {"subtitle_languages": ["en", "fr"]})
    assert configured["writesubtitles"] is True
    assert configured["writeautomaticsub"] is True
    assert configured["subtitleslangs"] == ["en", "fr"]
