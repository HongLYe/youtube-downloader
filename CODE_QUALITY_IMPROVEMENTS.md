# Code quality work

This record describes the quality changes included in Milestone 4 for the current GTK application.

## Error handling and logs

- `core/errors.py` classifies validation, yt-dlp, filesystem, FFmpeg, and service availability failures.
- Downloader methods return typed error codes alongside the existing success/error fields used by the GTK UI.
- Download operations include short request IDs in error results and logs.
- A circuit breaker temporarily blocks new download attempts after five consecutive failures and resets after 30 seconds.

## Verification

- Unit tests run with `python -m unittest discover -s tests -v`.
- Ruff runs with `ruff check .`.
- GitHub Actions builds a Linux PyInstaller package; GTK 4, libadwaita, and FFmpeg remain system dependencies.

The old PyWebView API bridge and Windows/macOS packaging notes were removed because the current interface is Linux-first GTK.
