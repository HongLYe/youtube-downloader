"""Start the native Linux desktop application."""
import logging
import shutil
import sys


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if not shutil.which("ffmpeg"):
        print("FFmpeg is required. Install it and ensure it is on PATH.", file=sys.stderr)
        return 1
    try:
        from native_ui.app import DownloaderApp
    except (ImportError, ValueError) as exc:
        print(f"Could not start the app: {exc}\nInstall GTK 4, libadwaita, PyGObject and yt-dlp; see README.md.", file=sys.stderr)
        return 1
    try:
        return DownloaderApp().run(sys.argv)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
