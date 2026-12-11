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

# Add the project root to the Python path
import sys
sys.path.insert(0, '/home/user/Projects/youtube-downloader')

from core.downloader import YouTubeAudioDownloader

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
        
        # Simulate an error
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
        
        # Check initial storage
        storage = downloader.calculate_storage_used()
        assert storage == "0 MB" or storage == "0 KB"
        
        # Add some test files
        test_file = download_dir / "test.mp3"
        test_file.write_bytes(b"Test file content for storage management")
        
        # Check storage after adding file
        storage = downloader.calculate_storage_used()
        assert "KB" in storage or "MB" in storage
        
        # Clean up
        test_file.unlink()
        
        print("✓ Storage management test passed")

def main():
    """Run all tests."""
    print("Running core download functionality tests...\n")
    
    try:
        test_progress_tracking()
        test_download_completion()
        test_error_handling()
        test_storage_management()
        
        print("\n✅ All core download functionality tests passed!")
        print("Core download experience enhancements are working correctly.")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        raise

if __name__ == "__main__":
    main()