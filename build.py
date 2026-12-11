#!/usr/bin/env python3
"""
Build script for YouTube Audio Downloader.
Creates standalone executables for distribution.
"""

import os
import sys
import shutil
import subprocess
import platform
from pathlib import Path


def run_command(cmd, cwd=None):
    """Run a command and return the result."""
    print(f"Running: {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    result = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str))
    if result.returncode != 0:
        print(f"Command failed with exit code {result.returncode}")
        return False
    return True


def clean_build_dirs():
    """Clean previous build directories."""
    dirs_to_clean = ["build", "dist", "__pycache__"]
    for dir_name in dirs_to_clean:
        path = Path(dir_name)
        if path.exists():
            print(f"Cleaning {dir_name}...")
            shutil.rmtree(path)
    
    # Clean __pycache__ in subdirectories
    for root, dirs, files in os.walk("."):
        for dir_name in dirs:
            if dir_name == "__pycache__":
                full_path = Path(root) / dir_name
                print(f"Cleaning {full_path}...")
                shutil.rmtree(full_path)


def build_executable():
    """Build the executable using PyInstaller."""
    spec_file = "youtube_downloader.spec"
    
    if not Path(spec_file).exists():
        print(f"Spec file {spec_file} not found!")
        return False
    
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        spec_file
    ]
    
    return run_command(cmd)


def create_release_package():
    """Create a release package with the executable and necessary files."""
    system = platform.system().lower()
    arch = platform.machine().lower()
    
    if system == "linux":
        exe_name = "YouTubeAudioDownloader"
        package_name = f"YouTubeAudioDownloader-linux-{arch}"
    elif system == "darwin":
        exe_name = "YouTubeAudioDownloader.app"
        package_name = f"YouTubeAudioDownloader-macos-{arch}"
    elif system == "windows":
        exe_name = "YouTubeAudioDownloader.exe"
        package_name = f"YouTubeAudioDownloader-windows-{arch}"
    else:
        print(f"Unsupported platform: {system}")
        return False
    
    dist_dir = Path("dist")
    if not dist_dir.exists():
        print("Dist directory not found. Build first.")
        return False
    
    exe_path = dist_dir / exe_name
    if not exe_path.exists():
        print(f"Executable not found at {exe_path}")
        return False
    
    # Create release directory
    release_dir = Path("release") / package_name
    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True)
    
    # Copy executable
    if exe_path.is_dir():  # macOS app bundle
        shutil.copytree(exe_path, release_dir / exe_name)
    else:
        shutil.copy2(exe_path, release_dir / exe_name)
    
    # Copy README
    if Path("README.md").exists():
        shutil.copy2("README.md", release_dir / "README.md")
    
    # Copy LICENSE
    if Path("LICENSE").exists():
        shutil.copy2("LICENSE", release_dir / "LICENSE")
    
    # Create archive
    archive_name = f"{package_name}.tar.gz" if system != "windows" else f"{package_name}.zip"
    archive_path = Path("release") / archive_name
    
    if system == "windows":
        cmd = ["powershell", "Compress-Archive", "-Path", str(release_dir / "*"), "-DestinationPath", str(archive_path), "-Force"]
    else:
        cmd = ["tar", "-czf", str(archive_path), "-C", str(release_dir.parent), release_dir.name]
    
    if run_command(cmd):
        print(f"Release package created: {archive_path}")
        return True
    
    return False


def main():
    """Main build function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Build YouTube Audio Downloader")
    parser.add_argument("--clean", action="store_true", help="Clean build directories before building")
    parser.add_argument("--package", action="store_true", help="Create release package after building")
    parser.add_argument("--all", action="store_true", help="Clean, build, and package")
    
    args = parser.parse_args()
    
    if args.all:
        args.clean = True
        args.package = True
    
    if args.clean:
        clean_build_dirs()
    
    print("Building YouTube Audio Downloader...")
    if not build_executable():
        print("Build failed!")
        sys.exit(1)
    
    print("Build successful!")
    
    if args.package:
        print("Creating release package...")
        if not create_release_package():
            print("Package creation failed!")
            sys.exit(1)
        print("Release package created successfully!")


if __name__ == "__main__":
    main()