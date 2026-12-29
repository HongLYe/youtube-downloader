# YouTube Audio Downloader

YouTube Audio Downloader is a Linux desktop app that saves audio from YouTube videos and playlists as **M4A or MP3**. It can add cover art and track details, keep a download history, and let you choose where files are saved.

The app downloads audio only. It does not save video.

## What you can do

- Download one video or a whole playlist.
- Choose M4A or MP3, with optional cover art and metadata.
- Search your history, play a file, show it in the file manager, or download it again.
- Choose a download folder and a light, dark, or system theme.

## Install and run

The current desktop app supports **Linux** and needs GTK 4, libadwaita, PyGObject, Python 3.11 or newer, and FFmpeg.

On Arch Linux or Omarchy:

```bash
sudo pacman -S gtk4 libadwaita python python-gobject ffmpeg git
git clone https://github.com/HongLYe/youtube-downloader.git
cd youtube-downloader
/usr/bin/python -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

FFmpeg must be available on your `PATH`. For other Linux distributions and package builds, see the [Linux distribution guide](DISTRIBUTION.md).

For full YouTube support, install [Deno](https://docs.deno.com/runtime/getting_started/installation/) and make sure the `deno` command is available on your `PATH`. The app installs yt-dlp's default dependencies, including its YouTube challenge solver, but the JavaScript runtime is a system dependency.

## Download audio

1. Open **Download Audio** and paste a YouTube video link.
2. Optionally select **Preview** to check the video details.
3. Choose M4A or MP3 and whether to add cover art and metadata.
4. Select **Download Audio**. The file appears in the configured Download Folder, which defaults to `~/Downloads/YouTube Audio`. Previously saved folders, including relative paths, remain unchanged.

To save a playlist, open **Playlist**, paste the playlist link, and select **Download Playlist**. A YouTube Mix is limited to the first 50 songs because YouTube generates its entries dynamically.

You can add more links while a download is running. The Download Queue shows each job and processes them one at a time. Use **Cancel** on a queued or running job, or **Retry** on a failed job. Cancellation takes effect at the next download or processing checkpoint; a network request or FFmpeg conversion already in progress may take time to finish. Partially downloaded files may remain. The queue is cleared when the app exits.

To schedule a download, enter a future local date and time in the Options field using `YYYY-MM-DD HH:MM`. Keep the app open: the in-memory queue is cleared on exit, and a scheduled job starts when its time has arrived and the current job has finished.

You can change the output folder from **Download Folder** and find past downloads under **History**.

## Optional cookies

Some videos require a signed-in YouTube account. You can place an exported cookies file named `www.youtube.com_cookies.txt` in the project directory. Keep this file private and do not share or commit it.

## Developer information

For the project layout, development setup, and tests, see the [developer guide](docs/DEVELOPER_GUIDE.md). To report a bug or propose a change, read [CONTRIBUTING.md](CONTRIBUTING.md) first.

Please download only content you have permission to save, and follow YouTube's terms and applicable copyright laws.

### Audio formats and quality

Choose M4A, MP3, Ogg Vorbis, FLAC, or WAV and a quality setting. FLAC and WAV
require the Best setting and can use substantially more disk space; converting a
lossy source to a lossless format cannot restore lost audio detail. Available
formats depend on the encoders compiled into your FFmpeg installation. Cover
art is embedded for M4A and MP3; it is not embedded for Ogg, FLAC, or WAV.

Playlist folders cannot be symbolic links. A download folder you explicitly select
may itself be a symbolic link. This check does not protect against a local user
replacing paths while a download is running, or against file-level symbolic links;
use a download folder that other users cannot modify. If history cannot be saved,
the app keeps downloaded files and reports the problem. Check access to the history
file shown in the warning; back up an invalid file before restoring valid history
and restarting the app.
