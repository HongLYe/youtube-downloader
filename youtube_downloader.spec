# -*- mode: python ; coding: utf-8 -*-

import os
import sys
from pathlib import Path

# Get the project root directory (spec file is in the project root)
PROJECT_ROOT = Path.cwd().absolute()

# Define paths
MAIN_SCRIPT = PROJECT_ROOT / "main.py"
UI_DIR = PROJECT_ROOT / "ui"
CORE_DIR = PROJECT_ROOT / "core"
API_DIR = PROJECT_ROOT / "api"
UTILS_DIR = PROJECT_ROOT / "utils"
ICONS_DIR = UI_DIR / "icons"

# Data files to include
datas = [
    # UI files
    (str(UI_DIR / "index.html"), "ui"),
    (str(UI_DIR / "styles.css"), "ui"),
    (str(UI_DIR / "script.js"), "ui"),
    # Icons
    *( (str(f), "ui/icons") for f in ICONS_DIR.glob("*.svg") ),
    # Settings and history files (will be created at runtime, but include defaults)
    (str(PROJECT_ROOT / "settings.json"), "."),
]

# Hidden imports that PyInstaller might miss
hiddenimports = [
    "core",
    "core.downloader",
    "core.validators",
    "core.__init__",
    "api",
    "api.bridge",
    "api.__init__",
    "utils",
    "utils.formatters",
    "utils.auth",
    "utils.platform",
    "utils.__init__",
    "yt_dlp",
    "yt_dlp.extractor",
    "yt_dlp.extractor.youtube",
    "webview",
    "webview.platforms",
    "webview.platforms.gtk",
    "webview.platforms.winforms",
    "webview.platforms.cocoa",
    "webview.platforms.qt",
    "webview.platforms.edgechromium",
    "webview.platforms.wkwebview",
    "json",
    "queue",
    "threading",
    "datetime",
    "pathlib",
    "re",
    "subprocess",
    "shutil",
    "tempfile",
]

# Exclude unnecessary modules to reduce size
excludes = [
    "tkinter",
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "PIL",
    "cv2",
    "torch",
    "tensorflow",
    "jupyter",
    "notebook",
    "IPython",
    "pytest",
    "setuptools",
    "wheel",
    "pip",
]

# Collect all yt-dlp extractors (needed for YouTube downloads)
from PyInstaller.utils.hooks import collect_submodules
yt_dlp_extractors = collect_submodules('yt_dlp.extractor')
hiddenimports.extend(yt_dlp_extractors)

# Build configuration
a = Analysis(
    [str(MAIN_SCRIPT)],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="YouTubeAudioDownloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Set to True for debugging
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICONS_DIR / "youtube.svg") if (ICONS_DIR / "youtube.svg").exists() else None,
)

# For macOS app bundle
if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="YouTubeAudioDownloader.app",
        icon=str(ICONS_DIR / "youtube.svg") if (ICONS_DIR / "youtube.svg").exists() else None,
        bundle_identifier="com.youtubeaudiodownloader",
        info_plist={
            "CFBundleName": "YouTube Audio Downloader",
            "CFBundleDisplayName": "YouTube Audio Downloader",
            "CFBundleVersion": "2.1.0",
            "CFBundleShortVersionString": "2.1.0",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "10.13",
        },
    )