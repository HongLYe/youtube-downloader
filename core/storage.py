"""Persistence for application settings and download history."""
import contextlib
import json
import os
import tempfile


class JsonStore:
    """Read and write the app's small JSON state files."""

    def __init__(self, settings_path, history_path):
        self.settings_path = settings_path
        self.history_path = history_path
        self._unreadable = set()

    @property
    def unreadable_paths(self):
        return tuple(sorted(self._unreadable))

    def _read(self, path, default):
        try:
            with open(path, encoding="utf-8") as stream:
                return json.load(stream)
        except FileNotFoundError:
            return default
        except (OSError, ValueError):
            self._unreadable.add(path)
            return default

    def _write(self, path, value):
        if path in self._unreadable:
            return False
        temporary_path = None
        try:
            directory = os.path.dirname(path)
            os.makedirs(directory, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=directory, delete=False
            ) as stream:
                temporary_path = stream.name
                json.dump(value, stream, indent=2, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, path)
            return True
        except (OSError, TypeError, ValueError):
            return False
        finally:
            if temporary_path and os.path.exists(temporary_path):
                with contextlib.suppress(OSError):
                    os.unlink(temporary_path)

    def load_settings(self, defaults):
        settings = self._read(self.settings_path, {})
        expected = {"download_folder": str, "theme": str, "presets": dict,
                    **dict.fromkeys(("auto_start", "download_cover", "add_metadata", "high_quality", "organize_files"), bool)}
        if (not isinstance(settings, dict) or any(
            key in settings and not isinstance(settings[key], kind) for key, kind in expected.items()
        )):
            self._unreadable.add(self.settings_path)
            return defaults
        return {**defaults, **settings}

    def save_settings(self, settings):
        return self._write(self.settings_path, settings)

    def load_history(self):
        history = self._read(self.history_path, [])
        if (not isinstance(history, list) or any(
            not isinstance(item, dict) or any(
                key in item and not isinstance(item[key], str)
                for key in ("title", "format", "file_path", "url")
            ) for item in history
        )):
            self._unreadable.add(self.history_path)
            return []
        return history

    def save_history(self, history):
        return self._write(self.history_path, history)
