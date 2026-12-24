# Linux distribution guide

The current desktop app uses GTK 4, libadwaita, and PyGObject. Windows and macOS packaging are not supported by this GTK build.

## Build prerequisites

Install the platform GTK runtime and FFmpeg, then create a Python environment that can access the system PyGObject package. On Arch Linux / Omarchy:

```bash
sudo pacman -S gtk4 libadwaita python-gobject ffmpeg
/usr/bin/python -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-build.txt
```

On Ubuntu, install `python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`, and `ffmpeg`, then use a virtual environment with system site packages.

## Build

From the repository root:

```bash
.venv/bin/python build.py --all
```

PyInstaller creates a one-folder application under `dist/` and a `tar.gz` archive under `release/`. The packaged application still needs GTK 4, libadwaita, and FFmpeg installed on the target Linux system.

## Checks

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/ruff check .
```

GitHub Actions runs these checks, builds the Linux package, and launches it briefly under a virtual display. This smoke test checks startup only; it does not verify downloads or replace a test on a target desktop. The build does not create Windows or macOS releases.

## Tagged releases

Releases use stable Semantic Versioning: `MAJOR.MINOR.PATCH`, with Git tags such
as `v2.1.0`. Update the version in `pyproject.toml` and merge the reviewed change
before creating a matching tag. Pushing that tag runs the dependency audit,
quality checks, and Linux package build. If those checks succeed and the tag
exactly matches the project version, CI creates a GitHub Release with generated
notes and the Linux archive attached. Pre-release and build-metadata tags are not
supported by this workflow. Creating and pushing a tag publishes a release;
only do so after obtaining the required release approval.

The automated asset is currently Linux-only. Verify the packaged application on
the target system before announcing a release.

## Update checks

The app checks GitHub for a newer stable release on startup, at most once per
24 hours. Disable “Check GitHub for updates” in Preferences to stop these
requests. The app provides a release link; it does not install updates.
