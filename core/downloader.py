"""Core YouTube audio downloader logic (UI-independent)."""
import contextlib
import copy
import logging
import os
import queue
import re
import shutil
import threading
import time
import uuid
from datetime import datetime
from typing import Any

import yt_dlp

from utils import format_duration, format_file_size, format_speed, setup_authentication

from .audio_formats import ENCODERS, output_extension, validate_audio_options
from .errors import CircuitOpenError, InvalidFormatError, InvalidURLError, classify_ytdlp_error
from .storage import JsonStore
from .validators import (
    clean_url,
    extract_playlist_id,
    is_playlist_url,
    is_valid_youtube_url,
    normalize_playlist_url,
)

logger = logging.getLogger(__name__)

MIX_DOWNLOAD_LIMIT = 50
MAX_PLAYLIST_ERROR_DETAILS = 3
METADATA_SOCKET_TIMEOUT = 15
SUPPORTED_FORMATS = set(ENCODERS)
_UNSAFE_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]')


def _safe_filename(value, limit):
    """Replace filesystem-reserved characters and cap the resulting name."""
    return _UNSAFE_FILENAME_CHARS.sub("_", str(value))[:limit]


class _YtDlpErrorCollector:
    """Collect item errors when yt-dlp continues through a playlist."""

    def __init__(self):
        self.errors = []

    def debug(self, _message):
        pass

    def warning(self, _message):
        pass

    def error(self, message):
        detail = str(message).removeprefix("ERROR: ").strip()
        if detail and detail not in self.errors:
            self.errors.append(detail)


class DownloadCancelled(Exception):
    """Stop yt-dlp at a safe cancellation checkpoint."""


class YouTubeAudioDownloader:
    """Handles YouTube audio downloads without any UI dependencies."""

    def __init__(self, output_dir=None, state_dir=None):
        self.output_dir = output_dir
        project_dir = os.path.dirname(os.path.dirname(__file__))
        config_dir = state_dir or os.path.join(
            os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "youtube-audio-downloader"
        )
        self.store = JsonStore(
            os.path.join(config_dir, "settings.json"),
            os.path.join(config_dir, "download_history.json"),
        )
        if state_dir is None:
            for filename in ("settings.json", "download_history.json"):
                old_path = os.path.join(project_dir, filename)
                new_path = os.path.join(config_dir, filename)
                if not os.path.exists(new_path) and os.path.isfile(old_path):
                    try:
                        os.makedirs(config_dir, exist_ok=True)
                        shutil.copy2(old_path, new_path)
                    except OSError:
                        pass

        # 1. Set the default path first (needed as a fallback for load_settings)
        self.song_dir = (os.path.join(output_dir, "songs") if output_dir is not None
                         else os.path.join(os.path.expanduser("~"), "Downloads", "YouTube Audio"))

        # 2. Load settings to check if the user has a custom folder saved
        self.settings = self.load_settings()

        # 3. Override with the custom folder if it exists in settings
        custom_folder = self.settings.get("download_folder")
        if custom_folder:
            self.song_dir = custom_folder

        # 4. FINALLY, create the directory.
        # This prevents creating the default 'downloads/songs' if a custom one is set!
        try:
            os.makedirs(self.song_dir, exist_ok=True)
        except OSError as exc:
            raise OSError(f"Could not initialize download folder {self.song_dir}: {exc}") from exc

        self._history_lock = threading.RLock()
        self.download_history = self.load_download_history()
        self.progress_queue: queue.Queue[Any] = queue.Queue()
        self.video_info_cache = {}
        self.last_error = None
        self._failure_count = 0
        self._last_failure_time = None
        self._circuit_open = False
        self._circuit_threshold = 5
        self._circuit_reset_timeout = 30.0

    # ===========================================================================
    # Settings & History Management
    # ===========================================================================
    def load_settings(self):
        defaults = {
            "auto_start": True,
            "download_cover": True,
            "add_metadata": True,
            "high_quality": False,
            "organize_files": True,
            "download_folder": self.song_dir,
            "total_downloads": 0,
            "storage_used": "0 MB",
            "last_download": "Never",
        }
        return self.store.load_settings(defaults)

    def save_settings(self, settings):
        candidate = copy.deepcopy(self.settings)
        candidate.update(copy.deepcopy(settings))
        if not self.store.save_settings(candidate):
            return False
        self.settings = candidate
        return True

    def load_download_history(self):
        return self.store.load_history()

    def save_download_history(self):
        with self._history_lock:
            saved = self.store.save_history(self.download_history)
            if not saved:
                logger.error("Could not save history to %s", self.store.history_path)
            return saved

    def add_to_history(self, download_data):
        # Lock acquisition orders completion and clear, including the disk write.
        with self._history_lock:
            download_data = dict(download_data)
            download_data.setdefault("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            path = download_data.get("file_path")
            previous = [item for item in self.download_history
                        if not path or item.get("file_path") != path]
            self.download_history = ([download_data] + previous)[:100]
            return self.save_download_history()

    def clear_download_history(self):
        with self._history_lock:
            self.download_history = []
            return self.save_download_history()

    def get_download_history(self):
        # Writers replace the list instead of mutating it, so reads never wait on disk I/O.
        return [dict(item) for item in self.download_history]

    def get_download_stats(self):
        return {
            "total_downloads": len(self.download_history),
            "storage_used": self.calculate_storage_used(),
            "last_download": self.get_last_download_time(),
        }

    def calculate_storage_used(self):
        try:
            total = 0
            for root, _, files in os.walk(self.song_dir):
                for f in files:
                    total += os.path.getsize(os.path.join(root, f))
            return format_file_size(total)
        except Exception:
            return "0 MB"

    def get_last_download_time(self):
        if self.download_history:
            return self.download_history[0].get("timestamp", "Unknown")
        return "Never"

    def _check_circuit_breaker(self, operation):
        """Reject work briefly after repeated upstream failures."""
        if not self._circuit_open:
            return
        if self._last_failure_time and time.monotonic() - self._last_failure_time >= self._circuit_reset_timeout:
            self._circuit_open = False
            self._failure_count = 0
            logger.info("Circuit breaker reset", extra={"operation": operation})
            return
        raise CircuitOpenError(operation, retry_after=int(self._circuit_reset_timeout))

    def _record_success(self):
        self._failure_count = 0
        self._circuit_open = False

    def _record_failure(self, operation):
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self._circuit_threshold:
            self._circuit_open = True
            logger.warning("Circuit breaker opened", extra={"operation": operation})

    @staticmethod
    def _check_cancel(options):
        event = options.get("_cancel_event")
        if event is not None and event.is_set():
            raise DownloadCancelled()

    def _build_download_options(self, output_template, format, options, *, playlist=False):
        """Build yt-dlp settings shared by single-video and playlist downloads."""
        ydl_options = {
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "noprogress": False,
            "progress_with_newline": True,
            "progress_hooks": [self.progress_hook],
            "quiet": playlist is False,
            "no_warnings": playlist is False,
            "noplaylist": not playlist,
            "retries": 3,
            "extractor_retries": 3,
            "fragment_retries": 3,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": format,
                "preferredquality": {"best": "0"}.get(options.get("quality"), options.get("quality", "256" if options.get("high_quality", False) else "192")),
            }],
        }
        def cancellation_hook(data):
            self._check_cancel(options)
            self.progress_hook(data)

        ydl_options["progress_hooks"] = [cancellation_hook]
        ydl_options["postprocessor_hooks"] = [lambda _data: self._check_cancel(options)]
        if options.get("subtitle_languages"):
            ydl_options["writesubtitles"] = True
            ydl_options["writeautomaticsub"] = True
            ydl_options["subtitleslangs"] = options["subtitle_languages"]
        if playlist:
            ydl_options["ignoreerrors"] = True
            # Give YouTube a little breathing room during long playlist runs.
            ydl_options["sleep_interval_requests"] = 0.5
        if options.get("metadata", True):
            ydl_options["postprocessors"].append({"key": "FFmpegMetadata"})
        if options.get("cover", True) and format in {"m4a", "mp3"}:
            ydl_options["writethumbnail"] = True
            ydl_options["postprocessors"].extend([
                {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
                {"key": "EmbedThumbnail", "already_have_thumbnail": False},
            ])
        setup_authentication(ydl_options)
        return ydl_options

    @staticmethod
    def _format_playlist_duration(seconds):
        if not seconds:
            return "Unknown"
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"

    @staticmethod
    def _file_size_or_unknown(path):
        return format_file_size(os.path.getsize(path)) if path and os.path.exists(path) else "Unknown"

    # ===========================================================================
    # URL Validation & Info Helpers
    # ===========================================================================
    def get_video_info(self, url, playlist=None):
        url = clean_url(url)
        if playlist is True and not is_playlist_url(url):
            return {"success": False, "error": "Enter a YouTube playlist URL containing a list parameter."}
        if playlist is True or (playlist is None and is_playlist_url(url)):
            return self.get_playlist_info(url)

        # Return cached result if available (avoids duplicate fetches per download)
        if url in self.video_info_cache:
            return self.video_info_cache[url]

        ydl_opts = {"quiet": True, "no_warnings": True, "noplaylist": True,
                    "socket_timeout": METADATA_SOCKET_TIMEOUT, "retries": 1, "extractor_retries": 1}
        setup_authentication(ydl_opts)

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            duration = info.get("duration", 0) or 0
            duration_str = format_duration(duration)

            upload_date = info.get("upload_date", "")
            if upload_date:
                with contextlib.suppress(Exception):
                    upload_date = datetime.strptime(upload_date, "%Y%m%d").strftime("%Y-%m-%d")

            description = info.get("description", "")
            if description:
                description = description[:200] + "..."

            result = {
                "success": True,
                "data": {
                    "title": info.get("title", "Unknown Title"),
                    "author": info.get("uploader", "Unknown Author"),
                    "duration": duration_str,
                    "upload_date": upload_date,
                    "description": description,
                    "thumbnail": info.get("thumbnail", ""),
                    "view_count": info.get("view_count", 0),
                    "like_count": info.get("like_count", 0),
                },
            }
            self.video_info_cache[url] = result
            return result
        except Exception as e:
            self.last_error = str(e)
            typed_error = classify_ytdlp_error(e)
            logger.warning("Could not load video information", extra={"url": url, "error_code": typed_error.code,
                                                                      "error": str(e)})
            return {"success": False, "error": str(typed_error), "error_code": typed_error.code}

    def get_playlist_info(self, url):
        """Get playlist metadata without extracting every video's details."""
        playlist_url = normalize_playlist_url(url)

        # First try with extract_flat for speed
        ydl_opts_flat = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "noplaylist": False,
                         "socket_timeout": METADATA_SOCKET_TIMEOUT, "retries": 1, "extractor_retries": 1}
        if (extract_playlist_id(playlist_url) or "").startswith("RD"):
            ydl_opts_flat["playlistend"] = MIX_DOWNLOAD_LIMIT
        setup_authentication(ydl_opts_flat)

        try:
            with yt_dlp.YoutubeDL(ydl_opts_flat) as ydl:
                info = ydl.extract_info(playlist_url, download=False)

            entries = list(info.get("entries") or [])
            is_mix = (extract_playlist_id(playlist_url) or "").startswith("RD")
            video_count = None if is_mix else info.get("playlist_count")
            if video_count is None:
                video_count = sum(1 for entry in entries if entry)

            description = info.get("description", "")
            if description:
                description = description[:200] + "..."

            thumbnail = info.get("thumbnail") or ""

            return {
                "success": True,
                "data": {
                    "title": info.get("title", "Unknown Playlist"),
                    "author": info.get("uploader", "Unknown Author"),
                    "duration": f"{video_count} videos" + (f" (up to {MIX_DOWNLOAD_LIMIT} for Mixes)" if is_mix else ""),
                    "upload_date": "Playlist",
                    "description": description,
                    "thumbnail": thumbnail,
                    "view_count": info.get("view_count", 0),
                    "like_count": info.get("view_count", 0),
                    "is_playlist": True,
                    "video_count": video_count,
                    "tracks": [
                        {"position": index, "title": entry.get("title") or "Unknown Title",
                         "duration": self._format_playlist_duration(entry.get("duration") or 0),
                         "thumbnail": entry.get("thumbnail") or ""}
                        for index, entry in enumerate(entries, 1) if isinstance(entry, dict)
                    ],
                },
            }
        except Exception as e:
            typed_error = classify_ytdlp_error(e)
            logger.warning("Could not load playlist information", extra={"url": playlist_url,
                                                                          "error_code": typed_error.code,
                                                                          "error": str(e)})
            return {"success": False, "error": str(typed_error), "error_code": typed_error.code}

    # ===========================================================================
    # Core Download (Single Song)
    # ===========================================================================
    def _download_folder_error(self) -> str | None:
        # Check at download time so startup can still offer Change Folder.
        try:
            os.makedirs(self.song_dir, exist_ok=True)
        except OSError as exc:
            return f"Could not prepare download folder {self.song_dir}: {exc}"
        if not os.access(self.song_dir, os.W_OK | os.X_OK):
            return f"Download folder is not writable: {self.song_dir}"
        return None

    def download_audio(self, url, format="m4a", options=None, playlist=None):
        url = clean_url(url)
        if not is_valid_youtube_url(url):
            error = InvalidURLError(url)
            return {"success": False, "error": "Invalid YouTube URL", "error_code": error.code}
        if format not in SUPPORTED_FORMATS:
            format_error = InvalidFormatError(format)
            return {"success": False, "error": "Unsupported audio format", "error_code": format_error.code}

        options = options or {}
        self.last_error = None

        # Route playlist URLs to playlist handler
        if playlist is True and not is_playlist_url(url):
            return {"success": False, "error": "Enter a YouTube playlist URL containing a list parameter."}
        if playlist is True or (playlist is None and is_playlist_url(url)):
            return self.download_playlist(url, format, options)

        audio_error = validate_audio_options(format, options.get("quality", "256" if options.get("high_quality", False) else "192"))
        if audio_error:
            return {"success": False, "error": audio_error}

        request_id = uuid.uuid4().hex[:8]
        try:
            self._check_circuit_breaker("download_audio")
        except CircuitOpenError as error:
            return {"success": False, "error": error.message, "error_code": error.code,
                    "retry_after": error.retry_after, "request_id": request_id}

        try:
            self._check_cancel(options)
            if folder_error := self._download_folder_error():
                return {"success": False, "error": folder_error}
            video_info = self.get_video_info(url, playlist=False)
            self._check_cancel(options)
            if not video_info["success"]:
                self._record_failure("download_audio")
                return video_info

            video_title = video_info["data"]["title"]
            ydl_opts = self._build_download_options(
                os.path.join(self.song_dir, "%(id)s.%(ext)s"), format, options
            )

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                result = ydl.extract_info(url, download=True)
                self._check_cancel(options)
                actual_file = ydl.prepare_filename(result)
                actual_file = os.path.splitext(actual_file)[0] + f".{output_extension(format)}"

            if not os.path.exists(actual_file):
                video_id = result.get("id", "")
                fallback = os.path.join(self.song_dir, f"{video_id}.{output_extension(format)}")
                if os.path.exists(fallback):
                    actual_file = fallback

            download_data = {
                "title": video_title,
                "format": format,
                "duration": video_info["data"]["duration"],
                "size": self._file_size_or_unknown(actual_file),
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "file_path": actual_file,
                "thumbnail": video_info["data"]["thumbnail"],
                "url": url,
            }
            saved = self.add_to_history(download_data)
            self._record_success()

            return {"success": True, "data": download_data, "history_warning": not saved}
        except Exception as e:
            if options.get("_cancel_event") and options["_cancel_event"].is_set():
                return {"success": False, "cancelled": True}
            self.last_error = str(e)
            self._record_failure("download_audio")
            typed_error = classify_ytdlp_error(e, request_id=request_id)
            logger.error("Audio download failed", extra={"request_id": request_id,
                                                          "error_code": typed_error.code, "error": str(e)})
            return {"success": False, "error": str(typed_error), "error_code": typed_error.code,
                    "request_id": request_id}

    # ===========================================================================
    # Playlist Download
    # ===========================================================================
    def download_playlist(self, url, format="m4a", options=None):
        if format not in SUPPORTED_FORMATS:
            error = InvalidFormatError(format)
            return {"success": False, "error": "Unsupported audio format", "error_code": error.code}
        options = options or {}
        error_message = validate_audio_options(format, options.get("quality", "256" if options.get("high_quality", False) else "192"))
        if error_message:
            return {"success": False, "error": error_message}
        playlist_url = normalize_playlist_url(url)
        request_id = uuid.uuid4().hex[:8]

        try:
            self._check_circuit_breaker("download_playlist")
        except CircuitOpenError as error:
            return {"success": False, "error": error.message, "error_code": error.code,
                    "retry_after": error.retry_after, "request_id": request_id}

        try:
            self._check_cancel(options)
            if folder_error := self._download_folder_error():
                return {"success": False, "error": folder_error}
            self.progress_queue.put(("progress", 0, "Loading playlist…", "Fetching playlist information before download."))
            playlist_info = self.get_playlist_info(playlist_url)
            self._check_cancel(options)
            if not playlist_info["success"]:
                self._record_failure("download_playlist")
                return playlist_info

            playlist_title = playlist_info["data"]["title"]
            video_count = playlist_info["data"]["video_count"]

            safe_title = _safe_filename(playlist_title, 100).strip(" .") or "playlist"
            playlist_folder = os.path.join(self.song_dir, safe_title) if options.get("organize_files", True) else self.song_dir
            # An explicitly chosen root symlink is supported; playlist subdirectory
            # symlinks are rejected, even when they point back inside the root.
            if playlist_folder != self.song_dir and os.path.islink(playlist_folder):
                return {"success": False, "error": "Playlist folder cannot be a symbolic link."}
            os.makedirs(playlist_folder, exist_ok=True)
            if playlist_folder != self.song_dir and os.path.islink(playlist_folder):
                return {"success": False, "error": "Playlist folder cannot be a symbolic link."}

            logger.info("Starting playlist download", extra={"playlist": playlist_title, "video_count": video_count,
                                                              "request_id": request_id})

            ydl_opts = self._build_download_options(
                os.path.join(playlist_folder, "%(title)s_%(id)s.%(ext)s"),
                format,
                options,
                playlist=True,
            )

            if (extract_playlist_id(playlist_url) or "").startswith("RD"):
                ydl_opts["playlistend"] = MIX_DOWNLOAD_LIMIT
            selected = options.get("playlist_items")
            if selected is not None:
                if not selected or any(not isinstance(item, int) or isinstance(item, bool) or item < 1 for item in selected):
                    return {"success": False, "error": "Select at least one valid playlist track."}
                ydl_opts["playlist_items"] = ",".join(str(item) for item in selected)
                video_count = len(selected)

            downloaded_count = 0
            history_warning = False
            completed_paths = set()
            error_collector = _YtDlpErrorCollector()
            ydl_opts["logger"] = error_collector

            def record_finished(info):
                nonlocal downloaded_count, history_warning
                path = info.get("filepath")
                if (not path or path in completed_paths or not os.path.isfile(path)
                        or os.path.islink(path) or not path.endswith(f".{output_extension(format)}")):
                    return
                completed_paths.add(path)
                song_data = {
                    "title": info.get("title") or "Unknown Title",
                    "format": format,
                    "duration": self._format_playlist_duration(info.get("duration") or 0),
                    "size": self._file_size_or_unknown(path),
                    "file_path": path,
                    "thumbnail": info.get("thumbnail") or "",
                    "url": info.get("webpage_url") or url,
                    "playlist_title": playlist_title,
                }
                if not self.add_to_history(song_data):
                    history_warning = True
                downloaded_count += 1

            class HistoryPostProcessor(yt_dlp.postprocessor.PostProcessor):
                def run(self, info):
                    record_finished(info)
                    return [], info

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.add_post_processor(HistoryPostProcessor(), when="after_move")
                try:
                    ydl.extract_info(playlist_url, download=True)
                    self._check_cancel(options)
                except Exception as e:
                    if options.get("_cancel_event") and options["_cancel_event"].is_set():
                        return {"success": False, "cancelled": True, "history_warning": history_warning,
                                "completed_count": downloaded_count}
                    self._record_failure("download_playlist")
                    typed_error = classify_ytdlp_error(e, request_id=request_id)
                    logger.error("Playlist download failed", extra={"request_id": request_id,
                                                                     "error_code": typed_error.code,
                                                                     "error": str(e)})
                    return {"success": False, "error": str(typed_error), "error_code": typed_error.code,
                            "request_id": request_id, "history_warning": history_warning,
                            "completed_count": downloaded_count}

            if downloaded_count == 0:
                self._record_failure("download_playlist")
                details = error_collector.errors[:MAX_PLAYLIST_ERROR_DETAILS]
                error_summary = " | ".join(details)
                if len(error_collector.errors) > len(details):
                    error_summary += f" | plus {len(error_collector.errors) - len(details)} more error(s)"
                return {
                    "success": False,
                    "error": "No videos could be downloaded from this playlist."
                    + (f" Errors: {error_summary}" if error_summary else ""),
                }

            self._record_success()
            error_details = error_collector.errors[:MAX_PLAYLIST_ERROR_DETAILS]
            error_summary = " | ".join(error_details)
            if len(error_collector.errors) > len(error_details):
                error_summary += f" | plus {len(error_collector.errors) - len(error_details)} more error(s)"

            try:
                total_size = format_file_size(sum(os.path.getsize(path) for path in completed_paths))
            except OSError:
                total_size = "Unknown size"

            return {
                "success": True,
                "history_warning": history_warning,
                "data": {
                    "title": f"{playlist_title} (Playlist - {downloaded_count}/{video_count} videos)",
                    "format": format,
                    "duration": f"{video_count} videos",
                    "size": total_size,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "file_path": playlist_folder,
                    "thumbnail": playlist_info["data"]["thumbnail"],
                    "url": url,
                    "is_playlist": True,
                    "video_count": downloaded_count,
                },
                "message": (
                    f"Downloaded {downloaded_count}/{video_count} videos to {playlist_folder}"
                    + (f"; item errors: {error_summary}" if error_summary else "")
                ),
            }
        except Exception as e:
            if options.get("_cancel_event") and options["_cancel_event"].is_set():
                return {"success": False, "cancelled": True}
            self._record_failure("download_playlist")
            typed_error = classify_ytdlp_error(e, request_id=request_id)
            logger.error("Playlist download failed", extra={"request_id": request_id,
                                                             "error_code": typed_error.code,
                                                             "error": str(e)})
            return {"success": False, "error": str(typed_error), "error_code": typed_error.code,
                    "request_id": request_id}

    # ===========================================================================
    # Progress Hook (callable, no self.window dependency)
    # ===========================================================================
    def progress_hook(self, d):
        """Progress callback that puts progress data into a queue for UI thread."""
        if d["status"] == "downloading":
            downloaded = d.get("downloaded_bytes", 0)
            total = d.get("total_bytes", 0)
            speed = d.get("speed", 0)
            eta = d.get("eta", 0)
            percent = (downloaded / total * 100) if total and total > 0 else 0

            speed_str = format_speed(speed)
            downloaded_str = format_file_size(downloaded)
            total_str = format_file_size(total) if total else "0 KB"
            eta_str = f"{int(eta // 60):02d}:{int(eta % 60):02d}" if eta else "--:--"

            details = f"Speed: {speed_str} | Downloaded: {downloaded_str} / {total_str} | ETA: {eta_str}"

            title = (d.get("info_dict") or {}).get("title")
            status = f"Downloading {title}… {percent:.1f}%" if title else f"Downloading... {percent:.1f}%"
            self.progress_queue.put(("progress", percent, status, details))

        elif d["status"] == "finished":
            self.progress_queue.put(("progress", 100, "Processing audio...", "Converting format..."))

        elif d["status"] == "error":
            self.last_error = d.get("error", "Unknown error")
            self.progress_queue.put(("progress", 0, "Error occurred", f"Error: {self.last_error}"))

    def process_progress_queue(self):
        """Process items from the progress queue (called by UI layer)."""
        try:
            while True:
                msg = self.progress_queue.get_nowait()
                if msg[0] == "progress":
                    # Return the data for the UI layer to handle
                    percent, status, details = msg[1], msg[2], msg[3]
                    yield {"type": "progress", "percent": percent, "status": status, "details": details}
                self.progress_queue.task_done()
        except queue.Empty:
            pass

    # ===========================================================================
    # Utilities
    # ===========================================================================
    def find_downloaded_file(self, video_title, format):
        """Find a downloaded file by video title and format."""
        try:
            clean_title = _safe_filename(video_title, 150)
            for filename in os.listdir(self.song_dir):
                if filename.endswith(f".{output_extension(format)}") and (
                    clean_title in filename or video_title in filename
                ):
                    return os.path.join(self.song_dir, filename)
            return None
        except Exception:
            return None

    def get_actual_file_size(self, file_path):
        """Get human-readable file size for a downloaded file."""
        if file_path and os.path.exists(file_path):
            return format_file_size(os.path.getsize(file_path))
        return "Unknown size"

    # ===========================================================================
    # Enhanced Progress Handling
    # ===========================================================================
    def get_progress_status(self):
        """Get current progress status for UI display."""
        try:
            # Try to get current progress from queue
            while not self.progress_queue.empty():
                msg = self.progress_queue.get_nowait()
                if msg[0] == "progress":
                    percent, status, details = msg[1], msg[2], msg[3]
                    return {
                        "percent": percent,
                        "status": status,
                        "details": details,
                        "error": self.last_error
                    }
        except Exception:
            pass
        # Return idle state with last_error if present
        return {
            "percent": 0,
            "status": "Idle",
            "details": "Ready to download",
            "error": self.last_error
        }
