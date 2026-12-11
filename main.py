# ===========================================================================
# YouTube Audio Downloader — Entry Point
# ===========================================================================
import logging
import shutil
import sys

import webview

from core import YouTubeAudioDownloader
from api.bridge import Api


# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Reduce noise from third-party loggers
logging.getLogger("yt_dlp").setLevel(logging.WARNING)
logging.getLogger("webview").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


def check_ffmpeg():
    """Verify FFmpeg is available on PATH before starting the app."""
    if shutil.which("ffmpeg") is None:
        logger.error("FFmpeg is not installed or not available in PATH")
        logger.error("Install FFmpeg and try again:")
        logger.error("  Windows: winget install ffmpeg  (or add ffmpeg to PATH)")
        logger.error("  macOS:   brew install ffmpeg")
        logger.error("  Linux:   sudo apt install ffmpeg")
        sys.exit(1)
    logger.info("FFmpeg found at %s", shutil.which("ffmpeg"))


def main():
    check_ffmpeg()
    downloader = YouTubeAudioDownloader()
    api = Api(downloader)

    window = webview.create_window(
        "YouTube Audio Downloader",
        "ui/index.html",
        width=1200,
        height=700,
        resizable=True,
        min_size=(900, 600),
        text_select=False,
        confirm_close=False,
        background_color="#1a1a2e",
        frameless=True,
        draggable=True,
    )

    api.set_window(window)

    window.expose(
        api.get_video_info,
        api.download_audio,
        api.get_download_stats,
        api.get_download_history,
        api.clear_download_history,
        api.get_settings,
        api.save_settings,
        api.open_download_folder,
        api.change_download_folder,
        api.play_audio,
        api.show_in_folder,
        api.close_app,
        api.minimize_app,
        api.toggle_fullscreen,
    )

    logger.info("Starting YouTube Audio Downloader")
    webview.start(debug=False, http_server=False, private_mode=True)


if __name__ == "__main__":
    main()