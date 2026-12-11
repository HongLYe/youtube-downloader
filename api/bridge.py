"""API bridge for PyWebView - handles threading and JS communication."""
import json
import logging
import os
import threading
import uuid

import webview

from core import YouTubeAudioDownloader
from core.validators import clean_url
from utils.platform import open_file as _open_platform

# Configure module logger
logger = logging.getLogger(__name__)


class Api:
    """Bridge between the core downloader and the UI layer."""

    def __init__(self, downloader=None):
        self.downloader = downloader or YouTubeAudioDownloader()
        self.window = None
        self.progress_thread = None

    def set_window(self, window):
        self.window = window
        self.start_progress_processing()

    def download_audio(self, url, format, options):
        url = clean_url(url)
        options = options or {}
        request_id = str(uuid.uuid4())[:8]

        def download_thread():
            try:
                logger.info("Download requested", extra={"url": url, "format": format, "request_id": request_id})

                self._js(
                    "if (typeof updateProgress === 'function') { "
                    "updateProgress(0, 'Starting download...', "
                    "'Speed: 0 KB/s | Downloaded: 0 KB / 0 KB | ETA: --:--'); "
                    "} "
                )

                result = self.downloader.download_audio(url, format, options)

                if result.get("success"):
                    message = result.get("message", "Download completed successfully!")
                    self._js(
                        "if (typeof onDownloadComplete === 'function') { "
                        f"onDownloadComplete({json.dumps(message)}, {json.dumps(result['data'])}); "
                        "} "
                    )
                else:
                    # result is already an error dict from the new error system
                    error_message = result.get("error", "Unknown error")
                    error_code = result.get("code", "UNKNOWN_ERROR")
                    retry_after = result.get("retry_after_seconds")
                    self._js(
                        "if (typeof onDownloadFailed === 'function') { "
                        f"onDownloadFailed({json.dumps(error_message)}, {json.dumps(error_code)}, {json.dumps(retry_after)}); "
                        "} "
                    )

            except Exception as e:
                logger.exception("Download thread error", extra={"url": url, "request_id": request_id})
                self._js(
                    "if (typeof onDownloadFailed === 'function') { "
                    f"onDownloadFailed({json.dumps('Download error: ' + str(e))}, 'INTERNAL_ERROR', null); "
                    "} "
                )

        threading.Thread(target=download_thread, daemon=True).start()
        return {"success": True, "message": "Download started...", "request_id": request_id}

    def start_progress_processing(self):
        def tick():
            import time
            while True:
                try:
                    # Get current progress status
                    progress_info = self.downloader.get_progress_status()
                    if self.window:
                        try:
                            percent = progress_info["percent"]
                            status = json.dumps(progress_info["status"])
                            details = json.dumps(progress_info["details"])
                            error = json.dumps(progress_info["error"]) if progress_info["error"] else "null"

                            self.window.evaluate_js(
                                f"""
                                if (typeof updateProgress === 'function') {{
                                    updateProgress({percent}, {status}, {details}, {error});
                                }}
                                """
                            )
                        except Exception as e:
                            logger.warning("Error evaluating JS for progress", extra={"error": str(e)})
                except Exception as e:
                    logger.warning("Error in progress processing", extra={"error": str(e)})
                time.sleep(0.1)

        if not self.progress_thread or not self.progress_thread.is_alive():
            self.progress_thread = threading.Thread(target=tick, daemon=True)
            self.progress_thread.start()

    def _js(self, code):
        if self.window:
            try:
                self.window.evaluate_js(code)
            except Exception as e:
                logger.warning("JS evaluation error", extra={"error": str(e)})

    def get_video_info(self, url):
        result = self.downloader.get_video_info(clean_url(url))
        return result

    def get_download_stats(self):
        return self.downloader.get_download_stats()

    def get_download_history(self):
        return self.downloader.get_download_history()

    def clear_download_history(self):
        return {"success": self.downloader.clear_download_history()}

    def get_settings(self):
        return self.downloader.settings

    def save_settings(self, settings):
        return {"success": self.downloader.save_settings(settings)}

    def open_download_folder(self):
        try:
            result = _open_platform(self.downloader.song_dir)
            return result
        except Exception as e:
            logger.exception("Error opening download folder")
            return {"success": False, "error": str(e)}

    def change_download_folder(self):
        try:
            if not self.window:
                return {"success": False, "error": "Window not initialized"}
            result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
            if result:
                folder_path = result[0]
                self.downloader.song_dir = folder_path
                self.downloader.settings["download_folder"] = folder_path
                self.downloader.save_settings({"download_folder": folder_path})
                return {"success": True, "folder": folder_path}
            return {"success": False, "error": "No folder selected"}
        except Exception as e:
            logger.exception("Error changing download folder")
            return {"success": False, "error": str(e)}

    def _validate_path(self, file_path):
        """Ensure the requested path is inside the download folder."""
        download_folder = os.path.realpath(self.downloader.song_dir)
        requested = os.path.realpath(file_path)
        if not requested.startswith(download_folder + os.sep) and requested != download_folder:
            return False, "Access denied: path outside download folder"
        return True, requested

    def play_audio(self, file_path):
        try:
            ok, result = self._validate_path(file_path)
            if not ok:
                return {"success": False, "error": result}
            return _open_platform(result)
        except Exception as e:
            logger.exception("Error playing audio")
            return {"success": False, "error": str(e)}

    def show_in_folder(self, file_path):
        try:
            ok, result = self._validate_path(file_path)
            if not ok:
                return {"success": False, "error": result}
            result = _open_platform(result, reveal=True)
            return result
        except Exception as e:
            logger.exception("Error showing in folder")
            return {"success": False, "error": str(e)}

    def close_app(self):
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass
        return {"success": True}

    def minimize_app(self):
        if self.window:
            try:
                self.window.minimize()
            except Exception:
                pass
        return {"success": True}

    def toggle_fullscreen(self):
        if self.window:
            try:
                self.window.toggle_fullscreen()
            except Exception:
                pass
        return {"success": True}