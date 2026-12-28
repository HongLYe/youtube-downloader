import json
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from core.downloader import YouTubeAudioDownloader

URL = "https://youtube.com/playlist?list=PL123"
INFO = {"success": True, "data": {"title": "Playlist", "video_count": 2, "thumbnail": ""}}


@pytest.fixture
def downloader(tmp_path):
    return YouTubeAudioDownloader(str(tmp_path / "out"), state_dir=str(tmp_path / "state"))


def test_history_add_and_clear_are_ordered_on_disk(downloader):
    entered = threading.Event()
    release = threading.Event()
    original = downloader.store.save_history

    def delayed(history):
        if history:
            entered.set()
            assert release.wait(5)
        return original(history)

    with patch.object(downloader.store, "save_history", side_effect=delayed):
        add = threading.Thread(target=downloader.add_to_history, args=({"title": "track"},))
        clear = threading.Thread(target=downloader.clear_download_history)
        add.start()
        assert entered.wait(5)
        clear.start()
        release.set()
        add.join(5)
        clear.join(5)
    assert not add.is_alive() and not clear.is_alive()
    assert downloader.get_download_history() == []
    with open(downloader.store.history_path, encoding="utf-8") as stream:
        assert json.load(stream) == []


@pytest.mark.parametrize("target_inside", [False, True])
def test_playlist_directory_symlinks_are_rejected(downloader, tmp_path, target_inside):
    root = Path(downloader.song_dir)
    target = root / "other" if target_inside else tmp_path / "outside"
    target.mkdir()
    (root / "Playlist").symlink_to(target, target_is_directory=True)
    with patch.object(downloader, "get_playlist_info", return_value=INFO), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        result = downloader.download_playlist(URL)
    assert not result["success"]
    assert "symbolic link" in result["error"]
    factory.assert_not_called()


def test_selected_root_symlink_is_supported(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "root"
    link.symlink_to(target, target_is_directory=True)
    with patch.object(YouTubeAudioDownloader, "load_settings", return_value={"download_folder": str(link)}):
        instance = YouTubeAudioDownloader(state_dir=str(tmp_path / "state"))
    with patch.object(instance, "get_playlist_info", return_value=INFO), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        factory.return_value.__enter__.return_value.extract_info.return_value = {"entries": []}
        instance.download_playlist(URL)
    assert (target / "Playlist").is_dir()
    factory.assert_called_once()


def test_completed_playlist_item_survives_cancellation_and_retry(downloader):
    cancel = threading.Event()
    with patch.object(downloader, "get_playlist_info", return_value=INFO), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        ydl = factory.return_value.__enter__.return_value
        path = Path(downloader.song_dir) / "Playlist" / "one.m4a"

        def extract(*args, **kwargs):
            path.write_bytes(b"audio")
            processor = ydl.add_post_processor.call_args.args[0]
            processor.run({"id": "one", "title": "One", "filepath": str(path)})
            cancel.set()
            raise RuntimeError("cancelled")

        ydl.extract_info.side_effect = extract
        result = downloader.download_playlist(URL, options={"_cancel_event": cancel})
        assert result["cancelled"] and result["completed_count"] == 1
        assert json.loads(Path(downloader.store.history_path).read_text())[0]["file_path"] == str(path)
        cancel.clear()
        def retry(*args, **kwargs):
            ydl.add_post_processor.call_args.args[0].run({"title": "One", "filepath": str(path)})
            return {"entries": []}
        ydl.extract_info.side_effect = retry
        assert downloader.download_playlist(URL)["success"]
    assert len(downloader.get_download_history()) == 1


def test_playlist_history_failure_is_reported_on_cancel(downloader):
    cancel = threading.Event()
    with patch.object(downloader, "get_playlist_info", return_value=INFO), patch.object(downloader.store, "save_history", return_value=False), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        ydl = factory.return_value.__enter__.return_value
        path = Path(downloader.song_dir) / "Playlist" / "one.m4a"
        def extract(*args, **kwargs):
            path.write_bytes(b"audio")
            ydl.add_post_processor.call_args.args[0].run({"title": "One", "filepath": str(path)})
            cancel.set()
            raise RuntimeError("cancelled")
        ydl.extract_info.side_effect = extract
        result = downloader.download_playlist(URL, options={"_cancel_event": cancel})
    assert result["cancelled"] and result["history_warning"]
    assert len(downloader.get_download_history()) == 1


def test_single_success_reports_failed_history_write(downloader):
    info = {"success": True, "data": {"title": "Song", "duration": "1:00", "thumbnail": ""}}
    with patch.object(downloader, "get_video_info", return_value=info), patch.object(downloader.store, "save_history", return_value=False), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        ydl = factory.return_value.__enter__.return_value
        ydl.extract_info.return_value = {"id": "VuREnzyIxns"}
        ydl.prepare_filename.return_value = str(Path(downloader.song_dir) / "song.webm")
        result = downloader.download_audio("https://youtube.com/watch?v=VuREnzyIxns")
    assert result["success"] and result["history_warning"]
    assert len(downloader.get_download_history()) == 1


def test_real_ytdlp_after_move_processor_records_completed_output(downloader):
    import yt_dlp

    path = Path(downloader.song_dir) / "Playlist" / "one.m4a"
    def extract(ydl, *args, **kwargs):
        path.write_bytes(b"audio")
        ydl.run_all_pps("after_move", {"title": "One", "filepath": str(path)})
        return {"entries": []}
    with patch.object(downloader, "get_playlist_info", return_value=INFO), patch.object(yt_dlp.YoutubeDL, "extract_info", extract):
        result = downloader.download_playlist(URL, options={"metadata": False, "cover": False})
    assert result["success"] and result["data"]["video_count"] == 1
    assert downloader.get_download_history()[0]["file_path"] == str(path)


def test_postprocessing_failure_does_not_record_intermediate_file(downloader):
    with patch.object(downloader, "get_playlist_info", return_value=INFO), patch("core.downloader.yt_dlp.YoutubeDL") as factory:
        ydl = factory.return_value.__enter__.return_value
        def extract(*args, **kwargs):
            path = Path(downloader.song_dir) / "Playlist" / "partial.webm"
            path.write_bytes(b"unfinished")
            raise RuntimeError("conversion failed")
        ydl.extract_info.side_effect = extract
        result = downloader.download_playlist(URL)
    assert not result["success"]
    assert downloader.get_download_history() == []


def test_malformed_history_and_replace_failure_preserve_files(downloader):
    history_path = Path(downloader.store.history_path)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text("{invalid", encoding="utf-8")
    downloader.load_download_history()
    assert not downloader.add_to_history({"title": "One"})
    assert history_path.read_text(encoding="utf-8") == "{invalid"
    downloader.store._unreadable.clear()
    with patch("core.storage.os.replace", side_effect=OSError("failed")):
        assert not downloader.add_to_history({"title": "Two"})
    assert history_path.read_text(encoding="utf-8") == "{invalid"
    assert len(downloader.get_download_history()) == 2
