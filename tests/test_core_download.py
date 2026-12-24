"""Focused checks for download progress and storage reporting."""

from unittest.mock import patch

from core.downloader import YouTubeAudioDownloader


def make_downloader(download_dir):
    """Keep test downloads and settings inside pytest's temporary directory."""
    with patch.object(
        YouTubeAudioDownloader,
        "load_settings",
        return_value={"download_folder": str(download_dir)},
    ):
        return YouTubeAudioDownloader(
            output_dir=str(download_dir), state_dir=str(download_dir / "state")
        )


def test_progress_status_starts_idle(tmp_path):
    downloader = make_downloader(tmp_path)

    assert downloader.get_progress_status() == {
        "percent": 0,
        "status": "Idle",
        "details": "Ready to download",
        "error": None,
    }


def test_finished_download_reports_audio_processing(tmp_path):
    downloader = make_downloader(tmp_path)

    downloader.progress_hook({"status": "finished"})

    assert list(downloader.process_progress_queue()) == [
        {
            "type": "progress",
            "percent": 100,
            "status": "Processing audio...",
            "details": "Converting format...",
        }
    ]


def test_download_error_is_reported_in_progress_status(tmp_path):
    downloader = make_downloader(tmp_path)

    downloader.progress_hook({"status": "error", "error": "Transfer failed"})

    assert downloader.get_progress_status() == {
        "percent": 0,
        "status": "Error occurred",
        "details": "Error: Transfer failed",
        "error": "Transfer failed",
    }


def test_storage_usage_includes_files_in_download_folder(tmp_path):
    downloader = make_downloader(tmp_path)
    (tmp_path / "track.mp3").write_bytes(b"audio data")

    assert downloader.calculate_storage_used() == "10.0 B"


def test_progress_status_includes_current_track_title(tmp_path):
    downloader = make_downloader(tmp_path)
    downloader.progress_hook(
        {
            "status": "downloading",
            "downloaded_bytes": 1,
            "total_bytes": 2,
            "info_dict": {"title": "Current track"},
        }
    )

    progress = downloader.get_progress_status()

    assert progress["status"] == "Downloading Current track… 50.0%"
    assert progress["percent"] == 50


def test_progress_queue_yields_updates_in_order(tmp_path):
    downloader = make_downloader(tmp_path)
    downloader.progress_queue.put(("progress", 25, "Downloading 25%", "First update"))
    downloader.progress_queue.put(("progress", 50, "Downloading 50%", "Second update"))

    messages = list(downloader.process_progress_queue())

    assert [message["percent"] for message in messages] == [25, 50]
    assert [message["details"] for message in messages] == ["First update", "Second update"]
