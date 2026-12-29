"""Offline integration of the playlist pipeline with yt-dlp and FFmpeg."""

import shutil
import wave
from pathlib import Path

import pytest
import yt_dlp

from core.downloader import YouTubeAudioDownloader


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")
@pytest.mark.parametrize("audio_format", ["m4a", "flac"])
def test_playlist_converts_local_audio_and_persists_history(tmp_path, monkeypatch, audio_format):
    source = tmp_path / "source.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        wav.writeframes(b"\0\0" * 4410)

    real_youtube_dl = yt_dlp.YoutubeDL

    class LocalYoutubeDL(real_youtube_dl):
        def __init__(self, options):
            super().__init__({**options, "enable_file_urls": True})

        def extract_info(self, url, *args, **kwargs):
            return super().extract_info(source.as_uri(), *args, **kwargs)

    monkeypatch.setattr("core.downloader.yt_dlp.YoutubeDL", LocalYoutubeDL)
    downloader = YouTubeAudioDownloader(str(tmp_path / "output"), state_dir=str(tmp_path))
    monkeypatch.setattr(downloader, "get_playlist_info", lambda url: {
        "success": True, "data": {"title": "Offline playlist", "video_count": 1, "thumbnail": ""}
    })
    result = downloader.download_playlist(
        "https://youtube.com/playlist?list=PL123", format=audio_format,
        options={"quality": "best", "metadata": False, "cover": False},
    )

    assert result["success"], result
    history = downloader.get_download_history()
    assert len(history) == 1
    assert history[0]["format"] == audio_format
    assert Path(history[0]["file_path"]).is_file()
    assert Path(history[0]["file_path"]).suffix == f".{audio_format}"
    reloaded = YouTubeAudioDownloader(str(tmp_path / "output"), state_dir=str(tmp_path))
    assert reloaded.get_download_history() == history
