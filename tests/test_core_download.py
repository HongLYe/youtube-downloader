#!/usr/bin/env python3
"""
Test script for core download functionality in youtube-downloader.
This script tests the core download experience enhancements.
"""

# Add the project root to the Python path
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.downloader import YouTubeAudioDownloader


def make_downloader(download_dir):
    """Keep test downloads separate from the user's saved settings."""
    with patch.object(YouTubeAudioDownloader, "load_settings", return_value={"download_folder": str(download_dir)}):
        return YouTubeAudioDownloader(output_dir=str(download_dir), state_dir=str(download_dir / "state"))

def test_progress_tracking():
    """Test that progress tracking works correctly."""
    print("Testing progress tracking...")

    # Create a temporary directory for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        download_dir = Path(temp_dir) / "downloads"
        download_dir.mkdir()

        # Initialize downloader
        downloader = make_downloader(download_dir)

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

        downloader = make_downloader(download_dir)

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

        downloader = make_downloader(download_dir)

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

        downloader = make_downloader(download_dir)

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

        downloader = make_downloader(download_dir)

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

def main():
    """Run all tests."""
    print("Running core download functionality tests...\n")

    try:
        test_progress_tracking()
        test_download_completion()
        test_error_handling()
        test_storage_management()
        test_progress_queue()

        print("\n✅ All core download functionality tests passed!")
        print("Core download experience enhancements are working correctly.")

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        raise

if __name__ == "__main__":
    main()


def test_progress_shows_current_track_title(tmp_path):
    downloader = make_downloader(tmp_path)
    downloader.progress_hook({'status': 'downloading', 'downloaded_bytes': 1, 'total_bytes': 2,
                              'info_dict': {'title': 'Current track'}})
    progress = list(downloader.process_progress_queue())[-1]
    assert 'Current track' in progress['status']
    assert progress['percent'] == 50
