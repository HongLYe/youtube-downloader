import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from core.downloader import YouTubeAudioDownloader


class DownloaderStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        output_dir = str(Path(self.temp.name) / "downloads")
        state_dir = str(Path(self.temp.name) / "state")
        with patch.object(YouTubeAudioDownloader, "load_settings", return_value={"download_folder": output_dir}):
            self.downloader = YouTubeAudioDownloader(output_dir, state_dir=state_dir)

    def test_settings_and_history_round_trip(self):
        self.assertTrue(self.downloader.save_settings({"theme": "dark"}))
        self.assertEqual(self.downloader.store.load_settings({})["theme"], "dark")
        record = {"title": "Track", "timestamp": "today"}
        self.assertTrue(self.downloader.add_to_history(record))
        self.assertEqual(self.downloader.get_download_history()[0], record)
        self.assertTrue(self.downloader.clear_download_history())
        self.assertEqual(self.downloader.get_download_history(), [])

    def test_history_is_newest_first_and_capped_at_one_hundred(self):
        for index in range(105):
            self.downloader.add_to_history({"title": str(index)})
        history = self.downloader.get_download_history()
        self.assertEqual(len(history), 100)
        self.assertEqual(history[0]["title"], "104")
        self.assertEqual(history[-1]["title"], "5")

    def test_stats_and_file_lookup_use_download_directory(self):
        music = Path(self.downloader.song_dir) / "A Song.mp3"
        music.write_bytes(b"1234")
        self.downloader.add_to_history({"title": "A Song", "timestamp": "yesterday"})
        self.assertEqual(self.downloader.find_downloaded_file("A Song", "mp3"), str(music))
        self.assertEqual(self.downloader.get_actual_file_size(str(music)), "4.0 B")
        self.assertEqual(self.downloader.get_actual_file_size(str(music) + ".missing"), "Unknown size")
        stats = self.downloader.get_download_stats()
        self.assertEqual(stats["total_downloads"], 1)
        self.assertEqual(stats["last_download"], "yesterday")
        self.assertEqual(self.downloader.calculate_storage_used(), "4.0 B")

    def test_download_options_respect_quality_metadata_cover_and_playlist(self):
        with patch("core.downloader.setup_authentication"):
            options = self.downloader._build_download_options("out/%(id)s.%(ext)s", "mp3", {
                "high_quality": True, "metadata": False, "cover": False,
            })
            self.assertEqual(options["postprocessors"], [{
                "key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "256",
            }])
            self.assertTrue(options["noplaylist"])
            self.assertNotIn("writethumbnail", options)

            options = self.downloader._build_download_options("out/%(title)s.%(ext)s", "m4a", {}, playlist=True)
        self.assertFalse(options["noplaylist"])
        self.assertTrue(options["ignoreerrors"])
        self.assertEqual(options["postprocessors"][0]["preferredquality"], "192")
        self.assertIn({"key": "FFmpegMetadata"}, options["postprocessors"])
        self.assertTrue(options["writethumbnail"])

    def test_video_info_is_cached_and_truncates_description(self):
        description = "d" * 240
        with patch("core.downloader.yt_dlp.YoutubeDL") as factory, patch("core.downloader.setup_authentication"):
            extractor = factory.return_value.__enter__.return_value
            extractor.extract_info.return_value = {
                "title": "Song", "uploader": "Artist", "duration": 65,
                "upload_date": "20240102", "description": description,
            }
            result = self.downloader.get_video_info(" https://youtube.com/watch?v=VuREnzyIxns ")
            cached = self.downloader.get_video_info("https://youtube.com/watch?v=VuREnzyIxns")
        self.assertEqual(result, cached)
        self.assertEqual(result["data"]["duration"], "1:05")
        self.assertEqual(result["data"]["upload_date"], "2024-01-02")
        self.assertEqual(len(result["data"]["description"]), 203)
        extractor.extract_info.assert_called_once()

    def test_video_info_and_download_errors_are_returned(self):
        with patch("core.downloader.yt_dlp.YoutubeDL", side_effect=RuntimeError("network failed")), patch(
            "core.downloader.setup_authentication"
        ):
            result = self.downloader.get_video_info("https://youtube.com/watch?v=VuREnzyIxns")
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "SERVICE_UNAVAILABLE")
        self.assertIn("network failed", result["error"])

        with patch.object(self.downloader, "get_video_info", return_value={"success": False, "error": "blocked"}):
            result = self.downloader.download_audio("https://youtube.com/watch?v=VuREnzyIxns")
        self.assertEqual(result, {"success": False, "error": "blocked"})

    def test_single_download_creates_history_from_output_file(self):
        url = "https://youtube.com/watch?v=VuREnzyIxns"
        output = Path(self.downloader.song_dir) / "VuREnzyIxns.m4a"
        info = {"success": True, "data": {"title": "Song", "duration": "2:00", "thumbnail": "cover"}}
        with patch.object(self.downloader, "get_video_info", return_value=info), patch(
            "core.downloader.setup_authentication"
        ), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
            extractor = factory.return_value.__enter__.return_value
            extractor.extract_info.return_value = {"id": "VuREnzyIxns"}
            extractor.prepare_filename.return_value = str(output.with_suffix(".webm"))

            def create_output(*_args, **_kwargs):
                output.write_bytes(b"audio")
                return {"id": "VuREnzyIxns"}

            extractor.extract_info.side_effect = create_output
            result = self.downloader.download_audio(url, options={"metadata": False, "cover": False})
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["file_path"], str(output))
        self.assertEqual(self.downloader.get_download_history()[0]["title"], "Song")


if __name__ == "__main__":
    unittest.main()


def test_failed_settings_save_does_not_leak_into_later_save(tmp_path):
    downloader = YouTubeAudioDownloader(output_dir=str(tmp_path / "out"), state_dir=str(tmp_path / "state"))
    original = dict(downloader.settings)
    with patch.object(downloader.store, "save_settings", return_value=False):
        assert not downloader.save_settings({"download_folder": str(tmp_path / "rejected"), "presets": {"x": {"quality": "best"}}})
    assert downloader.settings == original
    assert downloader.save_settings({"theme": "dark"})
    assert downloader.store.load_settings({})["download_folder"] == original["download_folder"]


def test_settings_own_nested_candidate_values(tmp_path):
    downloader = YouTubeAudioDownloader(output_dir=str(tmp_path / "out"), state_dir=str(tmp_path / "state"))
    presets = {"x": {"quality": "best"}}
    assert downloader.save_settings({"presets": presets})
    presets["x"]["quality"] = "128"
    assert downloader.settings["presets"]["x"]["quality"] == "best"


def test_default_folder_is_absolute_and_independent_of_working_directory(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    first = tmp_path / "first"
    first.mkdir()
    monkeypatch.chdir(first)
    downloader = YouTubeAudioDownloader(state_dir=str(tmp_path / "state"))
    assert downloader.song_dir == str(home / "Downloads" / "YouTube Audio")
    assert Path(downloader.song_dir).is_dir()


def test_saved_relative_folder_is_not_migrated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    state = tmp_path / "state"
    state.mkdir()
    (state / "settings.json").write_text('{"download_folder": "legacy/songs"}')
    downloader = YouTubeAudioDownloader(state_dir=str(state))
    assert downloader.song_dir == "legacy/songs"
    assert Path("legacy/songs").is_dir()


def test_folder_creation_failure_reports_error(tmp_path):
    output = tmp_path / "out"
    output.write_text("")
    with pytest.raises(OSError, match="Could not initialize download folder"):
        YouTubeAudioDownloader(output_dir=str(output), state_dir=str(tmp_path / "state"))


@pytest.mark.parametrize("method,url", [
    ("download_audio", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ("download_playlist", "https://www.youtube.com/playlist?list=PL1234567890"),
])
def test_read_only_saved_folder_allows_startup_but_rejects_download(tmp_path, method, url):
    state_dir = str(tmp_path / "state")
    folder = tmp_path / "saved-folder"
    folder.mkdir()
    downloader = YouTubeAudioDownloader(output_dir=str(tmp_path / "out"), state_dir=state_dir)
    assert downloader.save_settings({"download_folder": str(folder)})

    with patch("core.downloader.os.access", return_value=False), patch("core.downloader.yt_dlp.YoutubeDL") as ydl:
        restarted = YouTubeAudioDownloader(state_dir=state_dir)
        assert restarted.song_dir == str(folder)
        result = getattr(restarted, method)(url)
        assert result == {"success": False, "error": f"Download folder is not writable: {folder}"}
        ydl.assert_not_called()

    replacement = tmp_path / "replacement"
    replacement.mkdir()
    assert restarted.save_settings({"download_folder": str(replacement)})
    assert YouTubeAudioDownloader(state_dir=state_dir).song_dir == str(replacement)
