# Contributing

Thanks for helping improve YouTube Audio Downloader. This guide covers the project’s current development setup and the checks used before changes are merged.

## Before you start

- Search [open and closed issues](https://github.com/HongLYe/youtube-downloader/issues) for related work before reporting a bug or starting a larger change.
- For a bug report, include the steps to reproduce it, what you expected, what happened, and relevant error output. Remove personal data and credentials from logs.
- For a larger feature or a change to the app’s behavior, open an issue first so the scope can be discussed before you invest in implementation.
- Keep each pull request focused on one change. Link the related issue when there is one.

## Development environment

The desktop application currently targets Linux. Development requires Python 3.11 or newer, GTK 4, libadwaita, PyGObject, and FFmpeg. Install GTK, libadwaita, and PyGObject through your Linux distribution so Python can use the system libraries.

On Arch Linux or Omarchy:

```bash
sudo pacman -S gtk4 libadwaita python python-gobject ffmpeg git
git clone https://github.com/HongLYe/youtube-downloader.git
cd youtube-downloader
/usr/bin/python -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-build.txt
```

On another Linux distribution, install the equivalent GTK 4, libadwaita, PyGObject, Python, and FFmpeg packages, then follow the virtual environment and pip steps above. FFmpeg must be available on `PATH`.

Run the application from the repository root:

```bash
python main.py
```

See the [developer guide](docs/DEVELOPER_GUIDE.md) for the project layout and further setup notes.

## Make a change

1. Start from an up-to-date `main` branch and create a branch for your work. Names such as `fix/short-description`, `feat/short-description`, and `docs/short-description` make the purpose easy to scan.
2. Keep the change as small as practical and follow the existing code style and module boundaries. Download behavior belongs in `core/`, shared helpers in `utils/`, and GTK interaction in `native_ui/`.
3. Keep GTK widget updates on the GTK main thread. Run network and conversion work outside that thread, following the existing background-work patterns.
4. Add or update focused tests for behavior changes. Prefer tests that do not need a live YouTube request or a user’s account.
5. Do not commit cookies, credentials, personal settings, downloaded media, or generated build output. In particular, keep `www.youtube.com_cookies.txt` private.

Use a concise commit subject that explains the change. The project history commonly uses prefixes such as `feat:`, `fix:`, `docs:`, and `test:`.

## Run checks

Run the full test suite from the repository root:

```bash
python -m pytest
```

While working on one area, you can run its test module, for example:

```bash
python -m pytest tests/test_core_download.py
```

Before opening a pull request, run the full suite and the project’s static checks:

```bash
ruff check .
python -m mypy core utils main.py native_ui build.py
```

These are the same test, lint, and type-check commands used by the CI workflow. CI also audits Python dependencies and builds and smoke-tests the Linux package. If your change affects packaging, you can run the package build locally with:

```bash
python build.py --all
```

The package build needs the GTK and FFmpeg system libraries used by the application. For user-interface changes, also launch the app in a graphical Linux session and verify the affected behavior directly.

## Open a pull request

- Open the pull request against `main` and describe the user-visible or developer-visible change.
- Link any related issue and explain the reason for the change.
- Summarize the implementation and list the checks you ran. Include any checks that you could not run and why.
- For interface changes, include screenshots when they help reviewers understand the result.
- Keep the pull request ready for review: resolve conflicts and respond to review comments with the relevant follow-up changes.

CI must pass before a pull request is ready to merge. Maintainers handle releases and merges.
