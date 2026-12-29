# Developer Guide

YouTube Audio Downloader is a Linux desktop application built with Python, GTK 4, libadwaita, and yt-dlp.

## Project structure

- `main.py` checks for FFmpeg and starts the application.
- `native_ui/app.py` builds the GTK interface, handles user interaction, and runs downloads and metadata lookups in background threads.
- `native_ui/style.css` styles GTK widgets.
- `core/downloader.py` implements downloads, playlists, progress, settings, and history.
- `core/validators.py` validates YouTube URLs.
- `utils/` provides authentication, formatting, and desktop file operations.
- `tests/` contains focused behavior checks, grouped by feature:

  - `test_audio_formats.py` — output extensions, format and quality validation, and generated yt-dlp options.
  - `test_batch_import.py` — parsing pasted URLs and keeping invalid lines out of the import results.
  - `test_core_download.py` — initial progress, progress updates, download errors, and storage reporting.
  - `test_download_queue.py` — job order, retries, cancellation, scheduling, and queue state.
  - `test_download_routing.py` — playlist preview positions and selected-track routing.
  - `test_downloader_state.py` and `test_storage.py` — saved settings, history, and storage behavior.
  - `test_duplicates.py` and `test_history_path_security.py` — duplicate detection and safe history paths.
  - `test_folder_queue_guard.py` and `test_playlist_preview_guard.py` — stale UI selections and pending-job guards.
  - `test_formatters.py` and `test_validators.py` — shared formatting and YouTube URL handling.
  - `test_main.py` and `test_platform_and_auth.py` — startup, platform, and authentication behavior.
  - `test_presets.py` and `test_subtitles.py` — saved download presets and subtitle options.
  - `test_release_version.py` — release tag and project version consistency.
- `docs/` contains development documentation.

The interface posts background results to the GTK main thread using GLib and runs work in a managed executor. Preferences and download records live in `$XDG_CONFIG_HOME/youtube-audio-downloader` (or `~/.config/youtube-audio-downloader`); legacy project-local JSON files are copied there on first launch. Keep those files and downloaded media out of version control.

## Thread and state ownership

- GTK widgets and `DownloadQueue` transitions belong to the GTK main thread. The queue starts at most one download at a time. Background workers return results through `GLib.idle_add`; progress travels through the thread-safe progress queue and is polled on the main thread.
- Downloads and history clears share two executor threads; previews have two separate workers, so blocked previews cannot occupy download capacity. Each page has its own preview generation, one running request and at most one pending request; a newer request replaces the pending one. Downloader caches and circuit-breaker state are shared; they do not have a separate thread-ownership guarantee. Metadata requests use a 15-second socket timeout and one retry, not a total-operation deadline.
- History additions and clears can run on workers. A process-local reentrant lock covers each history mutation and its disk write; lock acquisition orders a clear against a completed download. Readers receive copies of the current list. Failed writes leave the in-memory change in place and are reported separately. This lock does not coordinate multiple processes. Settings are changed by the main thread and published only after a successful save.
- Cancelling a queued job marks it cancelled immediately; cancelling an active job sets an event checked before and during yt-dlp progress and postprocessing. It cannot forcibly interrupt a blocked network request or conversion. Completed playlist tracks are recorded after yt-dlp moves their final files. Shutdown sets the active job's cancellation event and cancels pending futures without waiting for running threads; workers check `closing` before posting results and queued callbacks check it again before touching the UI. A running request or conversion can outlive shutdown.

Batch imports accept at most 200 lines and 1 MB, rejecting the entire batch if either limit is exceeded. Queue rows are reused until their displayed state changes, and the user can remove finished jobs without removing queued or active jobs.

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

Run all focused tests together from the project directory:

```bash
python -m pip install -r requirements.txt -r requirements-build.txt
python -m pytest
```

Pytest reports each test separately, so a failure points to one behavior. To run one feature area while working on it, pass its test file, for example `python -m pytest tests/test_core_download.py`. Before finishing a change, run the full suite with `python -m pytest`.

For a coverage report, run `python -m pytest --cov=core --cov=utils --cov-report=term-missing`.

## Making changes

Keep GTK widget updates on the main thread and run network and conversion work in background threads. Put download behavior in `core/`, interface behavior in `native_ui/`, and shared helpers in `utils/`. Test the GTK interface on a desktop session and verify changes to the download engine independently where possible.
