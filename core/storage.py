"""Persistence for application settings and download history."""
import json
import os
import tempfile


class JsonStore:
    """Read and write the app's small JSON state files."""

    def __init__(self, settings_path, history_path):
        self.settings_path = settings_path
        self.history_path = history_path
        self._unreadable = set()

    def _read(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as stream:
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
                try:
                    os.unlink(temporary_path)
                except OSError:
                    pass

    def load_settings(self, defaults):
        settings = self._read(self.settings_path, {})
        return {**defaults, **settings} if isinstance(settings, dict) else defaults

    def save_settings(self, settings):
        return self._write(self.settings_path, settings)

    def load_history(self):
        history = self._read(self.history_path, [])
        return history if isinstance(history, list) else []

    def save_history(self, history):
        return self._write(self.history_path, history)
