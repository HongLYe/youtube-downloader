# Milestone 4: quality and Linux distribution

## Scope

Milestone 4 follows the native GTK 4/libadwaita application. The earlier PyWebView plan and Windows/macOS packaging targets no longer match the current app.

## Completed in this PR

- Added focused tests for downloader routing, state storage, typed error classification, and circuit-breaker behavior.
- Added typed errors while preserving the GTK UI's existing `{success, error}` result shape.
- Added structured logging and a small circuit breaker for repeated yt-dlp failures.
- Added Ruff, mypy, pytest, and PyInstaller development dependencies and Ruff configuration.
- Added GitHub Actions checks and a Linux-only PyInstaller package job.
- Added Linux build and runtime notes in [DISTRIBUTION.md](DISTRIBUTION.md).

## Remaining verification

- Confirm the PyInstaller package launches on a clean Linux system with GTK 4, libadwaita, and FFmpeg installed.
- Verify download flows against YouTube and validate the packaged install path.
- Windows and macOS support require a future UI platform decision.
