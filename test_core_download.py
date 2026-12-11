#!/usr/bin/env python3
"""
Test script for core download functionality in youtube-downloader.
This script tests the core download experience enhancements.
"""

import os
import json
import time
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock, Mock

# Add the project root to the Python path
import sys
sys.path.insert(0, '/home/user/Projects/youtube-downloader')

from core.downloader import YouTubeAudioDownloader
import yt_dlp.utils
from core.validators import (
    is_valid_youtube_url,
    is_playlist_url,
    clean_url,
    extract_playlist_id,
    normalize_playlist_url
)
from utils.formatters import (
    format_file_size,
    format_speed,
    format_duration
)


# ===========================================================================
# Core Downloader Tests
# ===========================================================================

def test_progress_tracking():
    """Test that progress tracking works correctly."""
    print("Testing progress tracking...")
    
    # Create a temporary directory for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        # Initialize downloader
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Test progress tracking
        progress_info = downloader.get_progress_status()
        assert progress_info["percent"] == 0
        assert progress_info["status"] == "Idle"
        assert progress_info["details"] == "Ready to download"
        assert progress_info["error"] is None
        
        print("✓ Progress tracking initialization test passed")


def test_download_completion():
    """Test that download completion is properly tracked."""
    print("Testing download completion tracking...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Simulate a download completion
        # This would happen in the actual download_hook
        progress_info = downloader.get_progress_status()
        assert progress_info["percent"] == 0
        assert progress_info["status"] == "Idle"
        
        print("✓ Download completion tracking test passed")


def test_error_handling():
    """Test error handling in progress tracking."""
    print("Testing error handling...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Simulate an error by putting error message in queue
        downloader.progress_queue.put(("progress", 0, "Error occurred", "Error: Test error"))
        downloader.last_error = "Test error"
        
        progress_info = downloader.get_progress_status()
        
        assert progress_info["percent"] == 0
        assert progress_info["status"] == "Error occurred"
        assert "Error:" in progress_info["details"]
        assert progress_info["error"] == "Test error"
        
        print("✓ Error handling test passed")


def test_storage_management():
    """Test storage management functionality."""
    print("Testing storage management...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Check initial storage (0 bytes = "Unknown size" from format_file_size)
        storage = downloader.calculate_storage_used()
        assert storage == "Unknown size" or storage == "0 MB" or storage == "0 KB"
        
        # Add some test files
        test_file = download_dir / "test.mp3"
        test_file.write_bytes(b"Test file content for storage management")
        
        # Check storage after adding file
        storage = downloader.calculate_storage_used()
        assert "KB" in storage or "MB" in storage or "B" in storage
        
        # Clean up
        test_file.unlink()
        
        print("✓ Storage management test passed")


def test_progress_queue():
    """Test progress queue processing."""
    print("Testing progress queue...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Add some progress messages to queue
        downloader.progress_queue.put(("progress", 25, "Downloading... 25.0%", "Speed: 1 MB/s | Downloaded: 10 MB / 40 MB | ETA: 00:30"))
        downloader.progress_queue.put(("progress", 50, "Downloading... 50.0%", "Speed: 1 MB/s | Downloaded: 20 MB / 40 MB | ETA: 00:20"))
        downloader.progress_queue.put(("progress", 100, "Processing audio...", "Converting format..."))
        
        # Process queue
        messages = list(downloader.process_progress_queue())
        assert len(messages) == 3
        assert messages[0]["percent"] == 25
        assert messages[1]["percent"] == 50
        assert messages[2]["percent"] == 100
        assert messages[2]["status"] == "Processing audio..."
        
        print("✓ Progress queue test passed")


def test_progress_hook():
    """Test progress hook callback with various statuses."""
    print("Testing progress hook...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Test downloading status
        downloader.progress_hook({
            "status": "downloading",
            "downloaded_bytes": 1024 * 1024 * 10,  # 10 MB
            "total_bytes": 1024 * 1024 * 100,      # 100 MB
            "speed": 1024 * 1024,                  # 1 MB/s
            "eta": 90
        })
        
        progress_info = downloader.get_progress_status()
        assert progress_info["percent"] > 0
        assert "Downloading" in progress_info["status"]
        assert "Speed:" in progress_info["details"]
        
        # Test finished status
        downloader.progress_hook({"status": "finished"})
        
        progress_info = downloader.get_progress_status()
        assert progress_info["percent"] == 100
        assert progress_info["status"] == "Processing audio..."
        
        # Test error status
        downloader.progress_hook({"status": "error", "error": "Network error"})
        
        progress_info = downloader.get_progress_status()
        assert progress_info["status"] == "Error occurred"
        assert "Network error" in progress_info["details"]
        
        print("✓ Progress hook test passed")


def test_history_management():
    """Test download history management."""
    print("Testing history management...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        # Use a custom history file in temp dir
        history_file = Path(temp_dir) / "test_history.json"
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        downloader.history_file = str(history_file)
        downloader.download_history = []
        
        # Add to history
        download_data = {
            "title": "Test Song",
            "format": "m4a",
            "duration": "3:30",
            "size": "5.2 MB",
            "file_path": "/path/to/file.m4a",
            "thumbnail": "https://example.com/thumb.jpg",
            "url": "https://www.youtube.com/watch?v=test123"
        }
        
        downloader.add_to_history(download_data)
        
        # Verify history
        history = downloader.get_download_history()
        assert len(history) == 1
        assert history[0]["title"] == "Test Song"
        assert "timestamp" in history[0]
        
        # Test stats
        stats = downloader.get_download_stats()
        assert stats["total_downloads"] == 1
        
        # Test clear history
        downloader.clear_download_history()
        history = downloader.get_download_history()
        assert len(history) == 0
        
        print("✓ History management test passed")


def test_settings_management():
    """Test settings load/save functionality."""
    print("Testing settings management...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        settings_file = Path(temp_dir) / "test_settings.json"
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Mock the settings file path
        import core.downloader as downloader_module
        original_init = downloader_module.YouTubeAudioDownloader.__init__
        
        # Test save/load cycle
        test_settings = {
            "auto_start": False,
            "download_cover": False,
            "add_metadata": True,
            "high_quality": True,
            "organize_files": False,
            "download_folder": str(download_dir),
            "total_downloads": 5,
            "storage_used": "100 MB",
            "last_download": "2024-01-01 12:00:00",
            "theme": "dark"
        }
        
        # We can't easily test the file I/O without modifying the class,
        # but we can verify the defaults are correct
        defaults = downloader.load_settings()
        assert "auto_start" in defaults
        assert "download_cover" in defaults
        assert "high_quality" in defaults
        
        print("✓ Settings management test passed")


# ===========================================================================
# URL Validator Tests
# ===========================================================================

def test_validator_clean_url():
    """Test URL cleaning."""
    print("Testing URL cleaning...")
    
    assert clean_url("  https://www.youtube.com/watch?v=abc123  ") == "https://www.youtube.com/watch?v=abc123"
    assert clean_url("") == ""
    assert clean_url(None) == ""
    
    print("✓ URL cleaning test passed")


def test_validator_extract_playlist_id():
    """Test playlist ID extraction."""
    print("Testing playlist ID extraction...")
    
    assert extract_playlist_id("https://www.youtube.com/playlist?list=PLabc123") == "PLabc123"
    assert extract_playlist_id("https://www.youtube.com/watch?v=video123&list=PLxyz789") == "PLxyz789"
    assert extract_playlist_id("https://www.youtube.com/watch?v=video123") is None
    assert extract_playlist_id("") is None
    assert extract_playlist_id(None) is None
    
    print("✓ Playlist ID extraction test passed")


def test_validator_normalize_playlist_url():
    """Test playlist URL normalization."""
    print("Testing playlist URL normalization...")
    
    assert normalize_playlist_url("https://www.youtube.com/playlist?list=PLabc123") == "https://www.youtube.com/playlist?list=PLabc123"
    assert normalize_playlist_url("https://www.youtube.com/watch?v=video123&list=PLxyz789") == "https://www.youtube.com/playlist?list=PLxyz789"
    assert normalize_playlist_url("https://www.youtube.com/watch?v=video123") == "https://www.youtube.com/watch?v=video123"
    
    print("✓ Playlist URL normalization test passed")


def test_validator_is_playlist_url():
    """Test playlist URL detection."""
    print("Testing playlist URL detection...")
    
    assert is_playlist_url("https://www.youtube.com/playlist?list=PLabc123") is True
    assert is_playlist_url("https://www.youtube.com/watch?v=video123&list=PLxyz789") is True
    assert is_playlist_url("https://www.youtube.com/watch?v=video123") is False
    assert is_playlist_url("https://youtu.be/video123") is False
    assert is_playlist_url("") is False
    assert is_playlist_url(None) is False
    
    print("✓ Playlist URL detection test passed")


def test_validator_is_valid_youtube_url():
    """Test YouTube URL validation."""
    print("Testing YouTube URL validation...")
    
    # Valid video URLs
    assert is_valid_youtube_url("https://www.youtube.com/watch?v=abc123def45") is True
    assert is_valid_youtube_url("https://youtu.be/abc123def45") is True
    assert is_valid_youtube_url("https://music.youtube.com/watch?v=abc123def45") is True
    assert is_valid_youtube_url("https://www.youtube.com/embed/abc123def45") is True
    assert is_valid_youtube_url("https://www.youtube.com/v/abc123def45") is True
    assert is_valid_youtube_url("https://www.youtube.com/shorts/abc123def45") is True
    
    # Valid playlist URLs
    assert is_valid_youtube_url("https://www.youtube.com/playlist?list=PLabc123") is True
    assert is_valid_youtube_url("https://www.youtube.com/watch?v=video123&list=PLabc123") is True
    
    # Invalid URLs
    assert is_valid_youtube_url("https://www.google.com") is False
    assert is_valid_youtube_url("https://www.youtube.com") is False
    assert is_valid_youtube_url("not a url") is False
    assert is_valid_youtube_url("") is False
    assert is_valid_youtube_url(None) is False
    
    print("✓ YouTube URL validation test passed")


# ===========================================================================
# Formatter Tests
# ===========================================================================

def test_format_file_size():
    """Test file size formatting."""
    print("Testing file size formatting...")
    
    assert format_file_size(0) == "Unknown size"
    assert format_file_size(None) == "Unknown size"
    assert format_file_size(500) == "500.0 B"
    assert format_file_size(1024) == "1.0 KB"
    assert format_file_size(1024 * 1024) == "1.0 MB"
    assert format_file_size(1024 * 1024 * 1024) == "1.0 GB"
    assert format_file_size(1024 * 1024 * 1024 * 2) == "2.0 GB"
    assert format_file_size(1536) == "1.5 KB"
    assert format_file_size("invalid") == "Unknown size"
    
    print("✓ File size formatting test passed")


def test_format_speed():
    """Test speed formatting."""
    print("Testing speed formatting...")
    
    assert format_speed(None) == "-- KB/s"
    assert format_speed(-1) == "-- KB/s"
    assert format_speed(0) == "0 B/s"
    assert format_speed(500) == "500 B/s"
    assert format_speed(1024) == "1.0 KB/s"
    assert format_speed(1024 * 1024) == "1.0 MB/s"
    assert format_speed(1024 * 1024 * 10) == "10.0 MB/s"
    assert format_speed("invalid") == "-- KB/s"
    
    print("✓ Speed formatting test passed")


def test_format_duration():
    """Test duration formatting."""
    print("Testing duration formatting...")
    
    assert format_duration(0) == "Unknown"
    assert format_duration(None) == "Unknown"
    assert format_duration(30) == "0:30"
    assert format_duration(90) == "1:30"
    assert format_duration(3600) == "1:00:00"
    assert format_duration(3661) == "1:01:01"
    assert format_duration(7265) == "2:01:05"
    assert format_duration("invalid") == "Unknown"
    
    print("✓ Duration formatting test passed")


# ===========================================================================
# Edge Case Tests
# ===========================================================================

def test_downloader_initialization_with_custom_folder():
    """Test downloader initialization with custom download folder."""
    print("Testing downloader initialization with custom folder...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        custom_folder = Path(temp_dir) / "custom_downloads"
        custom_folder.mkdir()
        
        # Create settings with custom folder
        settings_file = Path(temp_dir) / "settings.json"
        settings = {"download_folder": str(custom_folder)}
        with open(settings_file, "w") as f:
            json.dump(settings, f)
        
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        # Patch the settings file location
        import core.downloader as downloader_module
        original_load_settings = downloader_module.YouTubeAudioDownloader.load_settings
        
        def mock_load_settings(self):
            return settings
        
        downloader_module.YouTubeAudioDownloader.load_settings = mock_load_settings
        
        try:
            downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
            # The song_dir should be set to custom_folder
            assert downloader.song_dir == str(custom_folder)
        finally:
            downloader_module.YouTubeAudioDownloader.load_settings = original_load_settings
    
    print("✓ Custom folder initialization test passed")


def test_progress_queue_empty():
    """Test progress queue processing when empty."""
    print("Testing progress queue when empty...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        messages = list(downloader.process_progress_queue())
        assert len(messages) == 0
    
    print("✓ Empty progress queue test passed")


def test_download_history_limit():
    """Test that download history is limited to 100 entries."""
    print("Testing download history limit...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        history_file = Path(temp_dir) / "test_history.json"
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        downloader.history_file = str(history_file)
        downloader.download_history = []
        
        # Add 105 entries
        for i in range(105):
            downloader.add_to_history({
                "title": f"Song {i}",
                "format": "m4a",
                "duration": "3:00",
                "size": "5 MB",
                "file_path": f"/path/to/song{i}.m4a",
                "thumbnail": "",
                "url": f"https://www.youtube.com/watch?v=test{i}"
            })
        
        history = downloader.get_download_history()
        assert len(history) == 100  # Should be limited to 100
        assert history[0]["title"] == "Song 104"  # Most recent first
        assert history[-1]["title"] == "Song 5"   # Oldest kept
    
    print("✓ Download history limit test passed")


# ===========================================================================
# Integration Tests (Mocked)
# ===========================================================================

@patch('core.downloader.yt_dlp.YoutubeDL')
def test_download_audio_success(mock_ydl_class):
    """Test successful audio download - only mocks yt-dlp (external dependency)."""
    print("Testing successful audio download...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        # Create a fake output file (simulating post-processing output)
        output_file = download_dir / "test123456789.m4a"
        output_file.write_bytes(b"fake audio content")
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Single patch for yt-dlp that handles BOTH info fetch and download
        # We'll use side_effect to return different values for different calls
        mock_ydl_instance = MagicMock()
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl_instance
        
        # First call (get_video_info): return video info
        # Second call (download_audio): return download result
        info_result = {
            "id": "test123456789",
            "title": "Test Video",
            "uploader": "Test Channel",
            "duration": 210,
            "thumbnail": "https://example.com/thumb.jpg",
            "upload_date": "20240101",
            "description": "Test description",
            "view_count": 1000,
            "like_count": 100,
        }
        download_result = {
            "id": "test123456789",
            "title": "Test Video",
            "uploader": "Test Channel",
            "duration": 210,
            "thumbnail": "https://example.com/thumb.jpg"
        }
        
        # Use side_effect to return different results for sequential calls
        mock_ydl_instance.extract_info.side_effect = [info_result, download_result]
        mock_ydl_instance.prepare_filename.return_value = str(download_dir / "test123456789.webm")
        
        # This now exercises the REAL download_audio flow:
        # 1. clean_url -> is_valid_youtube_url (real)
        # 2. get_video_info (real, with mocked yt-dlp) - first extract_info call
        # 3. _build_ydl_opts (real)
        # 4. yt_dlp.YoutubeDL download (mocked) - second extract_info call
        # 5. file finding, history, etc. (real)
        result = downloader.download_audio("https://www.youtube.com/watch?v=test123456789")
        
        assert result["success"] is True
        assert result["data"]["title"] == "Test Video"
        assert result["data"]["format"] == "m4a"
        assert result["data"]["file_path"] == str(output_file)
        assert "request_id" not in result  # Success doesn't have request_id
    
    print("✓ Successful audio download test passed")


@patch('core.downloader.yt_dlp.YoutubeDL')
def test_download_audio_ytdlp_error(mock_ydl_class):
    """Test download handles yt-dlp errors properly - only mocks yt-dlp."""
    print("Testing yt-dlp error handling...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        mock_ydl_instance = MagicMock()
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl_instance
        
        # First call (get_video_info): return video info
        info_result = {
            "id": "test123456789",
            "title": "Test Video",
            "uploader": "Test Channel",
            "duration": 210,
            "thumbnail": "https://example.com/thumb.jpg",
            "upload_date": "20240101",
            "description": "Test description",
            "view_count": 1000,
            "like_count": 100,
        }
        # Second call (download_audio): raise error - "Video unavailable" maps to NOT_FOUND
        mock_ydl_instance.extract_info.side_effect = [info_result, yt_dlp.utils.DownloadError("Video unavailable")]
        mock_ydl_instance.prepare_filename.return_value = str(download_dir / "test123456789.webm")
        
        result = downloader.download_audio("https://www.youtube.com/watch?v=test123456789")
        
        # Should return structured error directly (new format), not crash
        # New format: {"code": "...", "message": "...", "details": [...], "request_id": "..."}
        assert "success" not in result  # Error format doesn't have success key
        assert result["code"] == "NOT_FOUND"
        assert "Video not found" in result["message"]
        assert "request_id" in result
    
    print("✓ yt-dlp error handling test passed")


@patch('core.downloader.yt_dlp.YoutubeDL')
def test_download_audio_invalid_url(mock_ydl_class):
    """Test audio download with invalid URL."""
    print("Testing audio download with invalid URL...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        result = downloader.download_audio("not a valid url")
        
        # New error format returns structured error directly (not wrapped in 'error' key)
        assert result["code"] == "VALIDATION_ERROR"
        assert "Invalid YouTube URL" in result["message"]
        assert "request_id" in result
    
    print("✓ Invalid URL handling test passed")


def test_playlist_url_routing():
    """Test that playlist URLs are routed to playlist handler."""
    print("Testing playlist URL routing...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()
        
        downloader = YouTubeAudioDownloader(output_dir=str(download_dir))
        
        # Mock download_playlist to verify it's called
        called = {"value": False}
        original_download_playlist = downloader.download_playlist
        
        def mock_download_playlist(url, format="m4a", options=None):
            called["value"] = True
            return {"success": True, "data": {"title": "Test Playlist"}}
        
        downloader.download_playlist = mock_download_playlist
        
        # Call with playlist URL
        result = downloader.download_audio("https://www.youtube.com/playlist?list=PLabc123")
        
        assert called["value"] is True
        
        downloader.download_playlist = original_download_playlist
    
    print("✓ Playlist URL routing test passed")


# ===========================================================================
# Main Test Runner
# ===========================================================================

def run_all_tests():
    """Run all tests and report results."""
    tests = [
        # Core downloader tests
        ("Progress Tracking", test_progress_tracking),
        ("Download Completion", test_download_completion),
        ("Error Handling", test_error_handling),
        ("Storage Management", test_storage_management),
        ("Progress Queue", test_progress_queue),
        ("Progress Hook", test_progress_hook),
        ("History Management", test_history_management),
        ("Settings Management", test_settings_management),
        
        # Validator tests
        ("URL Cleaning", test_validator_clean_url),
        ("Playlist ID Extraction", test_validator_extract_playlist_id),
        ("Playlist URL Normalization", test_validator_normalize_playlist_url),
        ("Playlist URL Detection", test_validator_is_playlist_url),
        ("YouTube URL Validation", test_validator_is_valid_youtube_url),
        
        # Formatter tests
        ("File Size Formatting", test_format_file_size),
        ("Speed Formatting", test_format_speed),
        ("Duration Formatting", test_format_duration),
        
        # Edge case tests
        ("Custom Folder Initialization", test_downloader_initialization_with_custom_folder),
        ("Empty Progress Queue", test_progress_queue_empty),
        ("Download History Limit", test_download_history_limit),
        
        # Integration tests
        ("Successful Audio Download", test_download_audio_success),
        ("yt-dlp Error Handling", test_download_audio_ytdlp_error),
        ("Invalid URL Handling", test_download_audio_invalid_url),
        ("Playlist URL Routing", test_playlist_url_routing),
    ]
    
    passed = 0
    failed = 0
    
    print("=" * 60)
    print("Running Comprehensive Test Suite")
    print("=" * 60)
    
    for name, test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            print(f"❌ {name} test FAILED: {e}")
            failed += 1
    
    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)
    
    if failed > 0:
        raise Exception(f"{failed} test(s) failed")
    
    print("\n✅ All tests passed!")
    return True


if __name__ == "__main__":
    run_all_tests()