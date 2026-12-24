"""Audio format capabilities supported by yt-dlp and FFmpeg."""

import subprocess

ENCODERS = {"m4a": "aac", "mp3": "libmp3lame", "vorbis": "libvorbis", "flac": "flac", "wav": "pcm_s16le"}
QUALITIES = {"128", "192", "256", "320", "best"}
LOSSLESS = {"flac", "wav"}


def output_extension(audio_format: str) -> str:
    return "ogg" if audio_format == "vorbis" else audio_format


def available_encoders() -> set[str]:
    try:
        result = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {parts[1] for line in result.stdout.splitlines() if len(parts := line.split()) >= 2 and parts[0].startswith("A")}


def validate_audio_options(audio_format: str, quality: str) -> str | None:
    if audio_format not in ENCODERS:
        return "Unsupported audio format."
    if quality not in QUALITIES:
        return "Unsupported audio quality."
    if audio_format in LOSSLESS and quality != "best":
        return "FLAC and WAV require the Best quality option."
    if ENCODERS[audio_format] not in available_encoders():
        return f"FFmpeg does not provide the encoder required for {audio_format.upper()}."
    return None
