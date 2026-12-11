# Distribution Guide

## Building Executables

### Prerequisites

- Python 3.10+
- FFmpeg (required for audio conversion)
- PyInstaller (`pip install pyinstaller`)

### Build Commands

```bash
# Clean and build
python build.py --clean

# Clean, build, and create release package
python build.py --all

# Or manually with PyInstaller
pyinstaller --clean --noconfirm youtube_downloader.spec
```

### Platform-Specific Notes

#### Linux
**Build dependencies:**
```bash
sudo apt-get install ffmpeg upx
```

**Runtime dependencies:**
```bash
sudo apt-get install libwebkit2gtk-4.1-0 libgtk-3-0 python3-gi python3-gi-cairo gir1.2-webkit2-4.1
```

The executable will be at `dist/YouTubeAudioDownloader`.

#### macOS
**Build dependencies:**
```bash
brew install ffmpeg upx
```

**Runtime dependencies:** None additional (uses system WebKit).

The app bundle will be at `dist/YouTubeAudioDownloader.app`.

#### Windows
**Build dependencies:**
```bash
choco install ffmpeg upx
```

**Runtime dependencies:** None additional (uses Edge WebView2).

The executable will be at `dist/YouTubeAudioDownloader.exe`.

### Release Packages

Release packages are created in the `release/` directory:
- Linux: `YouTubeAudioDownloader-linux-x86_64.tar.gz`
- macOS: `YouTubeAudioDownloader-macos-arm64.tar.gz` or `YouTubeAudioDownloader-macos-x86_64.tar.gz`
- Windows: `YouTubeAudioDownloader-windows-amd64.zip`

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/ci.yml`) automatically:
1. Runs tests on every push/PR
2. Builds executables for all three platforms on release/main branch
3. Creates release packages and attaches them to GitHub releases

### Required Secrets

No secrets required for basic builds. For signed releases on macOS/Windows, add:
- `APPLE_DEVELOPER_ID` - Apple Developer ID for code signing
- `APPLE_TEAM_ID` - Apple Team ID
- `WINDOWS_CERTIFICATE` - Base64 encoded code signing certificate
- `WINDOWS_CERT_PASSWORD` - Certificate password

## Testing the Build

### Quick Test
```bash
# Run the test suite
python test_core_download.py

# Run with pytest
pytest test_core_download.py -v
```

### Manual Test
```bash
# Run the built executable (Linux)
./dist/YouTubeAudioDownloader
```

## Troubleshooting

### "GTK cannot be loaded" / "QT cannot be loaded"
Install the GTK or Qt dependencies for your platform (see Platform-Specific Notes above).

### "ModuleNotFoundError: No module named 'gi'"
Install python3-gi and python3-gi-cairo.

### "FFmpeg not found"
Install FFmpeg and ensure it's in PATH.

### Large executable size
- Use UPX compression (enabled by default in spec)
- Review `excludes` list in spec file
- Consider using `--onefile` for smaller distribution (slower startup)

## Version Management

Update version in:
1. `pyproject.toml` - `version = "x.y.z"`
2. `ui/index.html` - `Version x.y.z` in About section
3. `youtube_downloader.spec` - `CFBundleVersion` and `CFBundleShortVersionString` for macOS

Then create a git tag:
```bash
git tag v2.1.0
git push origin v2.1.0
```

This will trigger the release workflow.