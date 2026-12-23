# Developer Guide

YouTube Audio Downloader is a Linux desktop application built with Python, GTK 4, libadwaita, and yt-dlp.

## Project structure

- `main.py` checks for FFmpeg and starts the application.
- `native_ui/app.py` builds the GTK interface, handles user interaction, and runs downloads and metadata lookups in background threads.
- `native_ui/style.css` styles GTK widgets.
- `core/downloader.py` implements downloads, playlists, progress, settings, and history.
- `core/validators.py` validates YouTube URLs.
- `utils/` provides authentication, formatting, and desktop file operations.
- `tests/` contains checks for the download engine.
- `docs/` contains development documentation.

The interface posts background results to the GTK main thread using GLib and runs work in a managed executor. Preferences and download records live in `$XDG_CONFIG_HOME/youtube-audio-downloader` (or `~/.config/youtube-audio-downloader`); legacy project-local JSON files are copied there on first launch. Keep those files and downloaded media out of version control.

## Setup and running

Install GTK 4, libadwaita, PyGObject, Python, yt-dlp, and FFmpeg using your Linux distribution's packages. On Arch Linux / Omarchy the packages are `gtk4`, `libadwaita`, `python-gobject`, `python-yt-dlp`, and `ffmpeg`.

If using a virtual environment, create it with access to the system PyGObject package:

```bash
/usr/bin/python -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Run the app from the project directory. FFmpeg must be available on PATH. Optional YouTube cookies can be supplied in `www.youtube.com_cookies.txt`.

Run the test suite from the project directory:

```bash
python -m pip install -r requirements.txt -r requirements-build.txt
python -m pytest
```

For a coverage report, run `python -m pytest --cov=core --cov=utils --cov-report=term-missing`.

## Making changes

Keep GTK widget updates on the main thread and run network and conversion work in background threads. Put download behavior in `core/`, interface behavior in `native_ui/`, and shared helpers in `utils/`. Test the GTK interface on a desktop session and verify changes to the download engine independently where possible.
