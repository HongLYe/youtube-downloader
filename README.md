# YouTube Audio Downloader

A Linux desktop application for downloading audio from YouTube videos and playlists. The interface uses GTK 4 and libadwaita, with no embedded web browser. It retains the original interface's sidebar, cards, colors, download options, history, and preferences.

## Requirements

- Linux with GTK 4 and libadwaita
- Python 3, PyGObject, yt-dlp and FFmpeg

On Arch Linux / Omarchy, install the distribution packages `gtk4`, `libadwaita`, `python-gobject`, `python-yt-dlp` and `ffmpeg`. If using a virtual environment, make sure it can access the system PyGObject package (for example, create it using `/usr/bin/python -m venv --system-site-packages .venv`). Install yt-dlp with `python -m pip install -r requirements.txt` when it is not available through your distribution. Use the same Python environment for PyGObject and yt-dlp.

Run from the project directory:

```bash
python main.py
```

The GTK interface is Linux-first; this version does not yet provide Windows or macOS packaging. Existing `settings.json` and `download_history.json` remain in use. The previous HTML/CSS/JavaScript files are kept in `ui/` as visual references and are not loaded by the application.

## Usage

Paste a video or playlist URL, optionally preview it, select M4A or MP3 and the cover/metadata options, and start the download. Download work runs in the background. Use History to search, re-download, play or reveal files; use Preferences and Download Folder to configure subsequent downloads. FFmpeg must be available on PATH. Place an optional `www.youtube.com_cookies.txt` in the project directory for authenticated downloads.

Please respect YouTube's terms and applicable copyright laws.
