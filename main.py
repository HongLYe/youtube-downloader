# ===========================================================================
# YouTube Audio Downloader — Entry Point
# ===========================================================================
import shutil
import sys

import webview

from core import YouTubeAudioDownloader
from api.bridge import Api


def check_ffmpeg():
    """Verify FFmpeg is available on PATH before starting the app."""
    if shutil.which("ffmpeg") is None:
        print("ERROR: FFmpeg is not installed or not available in PATH.", file=sys.stderr)
        print("Install FFmpeg and try again:", file=sys.stderr)
        print("  Windows: winget install ffmpeg  (or add ffmpeg to PATH)", file=sys.stderr)
        print("  macOS:   brew install ffmpeg", file=sys.stderr)
        print("  Linux:   sudo apt install ffmpeg", file=sys.stderr)
        sys.exit(1)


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

    webview.start(debug=False, http_server=False, private_mode=True)


if __name__ == "__main__":
    main()
