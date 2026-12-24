"""Validation for reusable download settings."""

from pathlib import Path

from .audio_formats import ENCODERS, LOSSLESS, QUALITIES


def build_preset(audio_format: str, quality: str, cover: bool, metadata: bool, folder: str) -> dict:
    if audio_format not in ENCODERS or quality not in QUALITIES:
        raise ValueError("Choose a supported format and quality.")
    if audio_format in LOSSLESS and quality != "best":
        raise ValueError("FLAC and WAV require Best quality.")
    if not folder or not Path(folder).is_dir():
        raise ValueError("The preset's download folder no longer exists.")
    if not isinstance(cover, bool) or not isinstance(metadata, bool):
        raise ValueError("Invalid cover art or metadata setting.")
    return {"format": audio_format, "quality": quality, "cover": cover, "metadata": metadata, "folder": folder}
