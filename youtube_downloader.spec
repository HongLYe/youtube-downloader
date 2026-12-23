# Linux-first PyInstaller build. GTK and libadwaita remain system runtime dependencies.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

project_root = Path.cwd()
hiddenimports = [
    "gi",
    "gi.repository.Adw",
    "gi.repository.Gdk",
    "gi.repository.GLib",
    "gi.repository.Gtk",
    "gi.repository.Pango",
    "native_ui.app",
    *collect_submodules("yt_dlp.extractor"),
]

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[(str(project_root / "native_ui" / "style.css"), "native_ui"), (str(project_root / "pyproject.toml"), ".")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "mypy", "ruff"],
    noarchive=False,
)

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YouTubeAudioDownloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name="YouTubeAudioDownloader",
)
