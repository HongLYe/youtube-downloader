"""GTK 4 interface; network and conversion work never runs on the UI thread."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango

from core import YouTubeAudioDownloader
from core.batch_import import parse_batch
from core.download_queue import DownloadJob, DownloadQueue
from core.duplicates import find_duplicate
from core.presets import build_preset
from core.subtitles import parse_subtitle_languages
from core.validators import is_valid_youtube_url
from utils.platform import open_file

MAX_BATCH_LINES = 200
MAX_BATCH_CHARS = 1_000_000


def label(text, css=None, wrap=False):
    item = Gtk.Label(label=text, xalign=0, wrap=wrap)
    if css:
        item.add_css_class(css)
    return item


def box(vertical=True, spacing=0, css=None):
    item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=spacing)
    if css:
        item.add_css_class(css)
    return item


def button(text, handler, css=None):
    item = Gtk.Button(label=text)
    if css:
        item.add_css_class(css)
    item.connect("clicked", handler)
    return item


class DownloaderApp(Adw.Application):
    download_action: Any
    playlist_action: Any

    def __init__(self):
        super().__init__(application_id="com.github.HongLYe.YoutubeDownloader")
        self.workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="youtube-downloader")
        self.preview_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="youtube-preview")
        self.closing = False
        self.downloader: Any = None  # Initialized when the GTK application activates.
        self.queue = DownloadQueue()
        self.queue_lists = {}
        self.queue_rows = {}
        self.queue_empty = {}
        self.pages = {}
        self.nav = {}
        self.inputs = {}
        self.cards = {}
        self.progress_widgets = {}
        self.schedule_inputs = {}
        self.active_page = "download"
        self.format = "m4a"
        self.cover = True
        self.metadata = True
        self.history_filter = "All"
        self.preview_generation = {"download": 0, "playlist": 0}
        self.preview_active = {"download": False, "playlist": False}
        self.preview_pending: dict[str, tuple[str, int] | None] = {"download": None, "playlist": None}
        self.playlist_preview_url = None
        self.playlist_checks = []

    def do_shutdown(self):
        self.closing = True
        if self.queue.active:
            self.queue.cancel(self.queue.active)
        self.workers.shutdown(wait=False, cancel_futures=True)
        self.preview_workers.shutdown(wait=False, cancel_futures=True)
        Adw.Application.do_shutdown(self)

    def do_activate(self):
        if self.props.active_window:
            self.props.active_window.present()
            return
        try:
            self.downloader = YouTubeAudioDownloader()
        except OSError as exc:
            self.window = Adw.ApplicationWindow(application=self, title="YouTube Audio Downloader")
            self.window.present()
            dialog = Adw.MessageDialog(transient_for=self.window, heading="Could not start", body=str(exc))
            dialog.add_response("quit", "Quit")
            dialog.connect("response", lambda *_: self.quit())
            dialog.present()
            return
        self.cover = self.downloader.settings.get("download_cover", True)
        self.metadata = self.downloader.settings.get("add_metadata", True)
        provider = Gtk.CssProvider()
        provider.load_from_path(os.path.join(os.path.dirname(__file__), "style.css"))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.window = Adw.ApplicationWindow(application=self, title="YouTube Audio Downloader", default_width=1200, default_height=700)
        self.window.set_size_request(900, 600)
        self.root = box(css="app-root")
        self.window.set_content(self.root)
        self.apply_theme(self.downloader.settings.get("theme", "system"))
        self.style_manager = Adw.StyleManager.get_default()
        self.style_manager.connect("notify::dark", lambda *_: self.update_dark_class())
        header = Adw.HeaderBar()
        header.set_title_widget(label("YouTube Audio Downloader", "window-title"))
        self.root.append(header)
        body = box(False)
        body.set_vexpand(True)
        self.root.append(body)
        sidebar = box(spacing=5, css="sidebar")
        sidebar.set_size_request(220, -1)
        body.append(sidebar)
        sidebar.append(label("LIBRARY", "nav-heading"))
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_hexpand(True)
        self.stack.set_vexpand(True)
        for key, title, icon in [("download", "Download Audio", "folder-download-symbolic"), ("playlist", "Playlist", "view-list-symbolic"), ("history", "History", "document-open-recent-symbolic"), ("preferences", "Preferences", "emblem-system-symbolic"), ("folder", "Download Folder", "folder-symbolic"), ("about", "About", "help-about-symbolic")]:
            if key == "history":
                sidebar.append(label("MANAGE", "nav-heading"))
            if key == "preferences":
                sidebar.append(label("SETTINGS", "nav-heading"))
            nav = Gtk.Button()
            row = box(False, 10)
            row.append(Gtk.Image.new_from_icon_name(icon))
            row.append(label(title))
            nav.set_child(row)
            nav.add_css_class("nav-button")
            nav.connect("clicked", lambda _b, name=key: self.navigate(name))
            sidebar.append(nav)
            self.nav[key] = nav
        body.append(self.stack)
        self.make_download_page("download", "Download Audio", "Paste YouTube video URL here…")
        self.make_download_page("playlist", "Playlist Download", "Paste YouTube playlist URL here…")
        self.make_history_page()
        self.make_preferences_page()
        self.make_folder_page()
        self.make_about_page()
        self.status = label("Ready", "statusbar")
        self.root.append(self.status)
        self.refresh_queue()
        self.navigate("download")
        self.update_dark_class()
        self.window.present()
        if self.downloader.store.unreadable_paths:
            paths = "\n".join(self.downloader.store.unreadable_paths)
            dialog = Adw.MessageDialog(transient_for=self.window, heading="Some saved data could not be read", body=(
                f"These files were preserved and will not be overwritten:\n{paths}\n\n"
                "Close the app, back up the files, then restore valid files or move them elsewhere before restarting."
            ))
            dialog.add_response("ok", "OK")
            dialog.present()
        GLib.timeout_add_seconds(1, self.poll_scheduled_jobs)

    def apply_theme(self, theme):
        style = {"dark": Adw.ColorScheme.FORCE_DARK, "light": Adw.ColorScheme.FORCE_LIGHT}.get(theme, Adw.ColorScheme.DEFAULT)
        Adw.StyleManager.get_default().set_color_scheme(style)

    def update_dark_class(self):
        if Adw.StyleManager.get_default().get_dark():
            self.root.add_css_class("dark")
        else:
            self.root.remove_css_class("dark")

    def navigate(self, name):
        self.active_page = name
        self.stack.set_visible_child_name(name)
        for key, nav in self.nav.items():
            if key == name:
                nav.add_css_class("selected")
            else:
                nav.remove_css_class("selected")
        if name == "history":
            self.refresh_history()

    def page(self, name, title):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        page = box(spacing=18, css="page")
        page.set_hexpand(True)
        page.append(label(title, "page-title"))
        scroll.set_child(page)
        self.stack.add_named(scroll, name)
        self.pages[name] = page
        return page

    def card(self, page, title):
        card = box(spacing=14, css="card")
        if title:
            card.append(label(title, "card-title"))
        page.append(card)
        return card

    def make_download_page(self, name, title, placeholder):
        page = self.page(name, title)
        card = self.card(page, "YouTube URL")
        row = box(False, 8)
        entry = Gtk.Entry(placeholder_text=placeholder, hexpand=True)
        entry.connect("activate", lambda _e, n=name: self.fetch_info(n))
        row.append(entry)
        row.append(button("Paste", lambda _b, n=name: self.paste(n)))
        row.append(button("Preview", lambda _b, n=name: self.fetch_info(n)))
        card.append(row)
        self.inputs[name] = entry
        preview = self.card(page, "Video Info" if name == "download" else "Playlist Info")
        preview_text = label("", "preview-text", True)
        preview.append(preview_text)
        preview.set_visible(False)
        self.cards[name] = (preview, preview_text)
        if name == "playlist":
            self.playlist_tracks = box(spacing=4)
            preview.append(self.playlist_tracks)
        options = self.card(page, "Options")
        format_row = box(False, 8, "format-row")
        format_label = label("Audio format", "option-title")
        format_row.append(format_label)
        formats = [("FLAC — Lossless", "flac"), ("WAV — Lossless", "wav"), ("M4A — High quality", "m4a"), ("Ogg Vorbis — Open format", "vorbis"), ("MP3 — Universal", "mp3")]
        format_dropdown = Gtk.DropDown.new_from_strings([title for title, _value in formats])
        format_dropdown.set_hexpand(True)
        format_dropdown.set_selected([value for _title, value in formats].index(self.format))
        format_dropdown.connect("notify::selected", self.format_changed, name, [value for _title, value in formats])
        format_row.append(format_dropdown)
        setattr(self, f"{name}_format", format_dropdown)

        for value, icon_name, accessible_name in [
            ("cover", "insert-image-symbolic", "Cover Art"),
            ("metadata", "document-properties-symbolic", "Metadata"),
        ]:
            toggle = Gtk.ToggleButton(child=Gtk.Image.new_from_icon_name(icon_name))
            toggle.set_active(getattr(self, value))
            toggle.set_tooltip_text(accessible_name)
            toggle.update_property([Gtk.AccessibleProperty.LABEL], [accessible_name])
            toggle.add_css_class("option-icon-toggle")
            toggle.connect("toggled", self.option_changed, name, value)
            format_row.append(toggle)
            setattr(self, f"{name}_{value}", toggle)
        options.append(format_row)
        schedule = Gtk.Entry(placeholder_text="Optional start time: YYYY-MM-DD HH:MM (local)")
        options.append(schedule)
        self.schedule_inputs[name] = schedule
        options.append(label("Quality", "option-title"))
        quality = Gtk.DropDown.new_from_strings(["128 kbps", "192 kbps", "256 kbps", "320 kbps", "Best"])
        quality.set_selected(2 if self.downloader.settings.get("high_quality", False) else 1)
        setattr(self, f"{name}_quality", quality)
        options.append(quality)
        options.append(label("FLAC and WAV require Best quality and can create large files. Cover art is embedded only in M4A and MP3.", "muted", True))
        subtitle_switch = Gtk.CheckButton(label="Download subtitles (including automatic captions, when available)")
        setattr(self, f"{name}_subtitles", subtitle_switch)
        options.append(subtitle_switch)
        subtitle_languages = Gtk.Entry(placeholder_text="Subtitle languages, e.g. en, fr", text="en")
        setattr(self, f"{name}_subtitle_languages", subtitle_languages)
        options.append(subtitle_languages)
        presets = self.card(page, "Download presets")
        preset_name = Gtk.Entry(placeholder_text="Preset name")
        setattr(self, f"{name}_preset_name", preset_name)
        presets.append(preset_name)
        preset_row = box(False, 8)
        preset_list = Gtk.DropDown.new_from_strings(self.preset_names())
        preset_list.set_hexpand(True)
        setattr(self, f"{name}_preset_list", preset_list)
        preset_row.append(preset_list)
        preset_row.append(button("Apply", lambda _b, n=name: self.apply_preset(n)))
        preset_row.append(button("Save current", lambda _b, n=name: self.save_preset(n)))
        presets.append(preset_row)
        progress = self.card(page, "Download Progress")
        bar = Gtk.ProgressBar(show_text=True)
        status = label("Starting…", "muted", True)
        progress.append(bar)
        progress.append(status)
        progress.set_visible(False)
        self.progress_widgets[name] = (progress, bar, status)
        action = button("Download Audio" if name == "download" else "Download Playlist", lambda _b, n=name: self.start_download(n), "primary-action")
        action.set_halign(Gtk.Align.END)
        page.append(action)
        setattr(self, name + "_action", action)
        queue_card = self.card(page, "Download Queue")
        queue_card.append(button("Remove finished", lambda _b: self.remove_finished_jobs()))
        queue_list = box(spacing=8)
        queue_card.append(queue_list)
        self.queue_lists[name] = queue_list
        self.queue_rows[name] = {}
        if name == "download":
            batch = self.card(page, "Batch Import")
            batch.append(label("Enter one video or playlist URL per line (maximum 200 lines and 1 MB).", "muted"))
            self.batch_input = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
            self.batch_input.set_size_request(-1, 110)
            batch.append(self.batch_input)
            self.batch_errors = label("", "muted", True)
            batch.append(self.batch_errors)
            actions = box(False, 8)
            actions.append(button("Import Text File", lambda _b: self.import_batch_file()))
            actions.append(button("Add to Queue", lambda _b: self.add_batch()))
            batch.append(actions)

    def import_batch_file(self):
        dialog = Gtk.FileChooserNative(title="Import URL list", transient_for=self.window, action=Gtk.FileChooserAction.OPEN, accept_label="Import", cancel_label="Cancel")
        def respond(chooser, response):
            if response == Gtk.ResponseType.ACCEPT:
                selected = chooser.get_file()
                path = selected.get_path() if selected else None
                try:
                    if not path:
                        raise ValueError("Choose a local text file.")
                    with open(path, encoding="utf-8") as source:
                        content = source.read(1_000_001)
                    if len(content) > 1_000_000:
                        raise ValueError("The file is too large (maximum 1 MB).")
                    self.batch_input.get_buffer().set_text(content)
                    self.batch_errors.set_label("")
                except (OSError, UnicodeError, ValueError) as exc:
                    self.batch_errors.set_label("Could not import file: " + str(exc))
            chooser.destroy()
        dialog.connect("response", respond)
        dialog.show()

    def add_batch(self):
        buffer = self.batch_input.get_buffer()
        content = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        if len(content.encode("utf-8")) > MAX_BATCH_CHARS or len(content.splitlines()) > MAX_BATCH_LINES:
            self.batch_errors.set_label("Batch exceeds the limit of 200 lines or 1 MB. No items were added.")
            return
        valid, errors = parse_batch(content)
        self.batch_errors.set_label("\n".join(f"Line {number}: {value[:120]}" for number, value in errors))
        options = {"cover": self.cover, "metadata": self.metadata, "high_quality": self.downloader.settings.get("high_quality", False), "organize_files": self.downloader.settings.get("organize_files", True)}
        if hasattr(self, "download_quality"):
            options["quality"] = ("128", "192", "256", "320", "best")[self.download_quality.get_selected()]
        for url, playlist in valid:
            self.queue.add(url, self.format, options, playlist)
        self.status.set_label(f"Added {len(valid)} download(s); {len(errors)} invalid line(s).")
        self.refresh_queue()
        self.start_next_job()

    def preset_names(self):
        presets = self.downloader.settings.get("presets", {})
        return ["Choose a preset"] + (sorted(name for name in presets if isinstance(name, str)) if isinstance(presets, dict) else [])

    def save_preset(self, name):
        preset_name = getattr(self, f"{name}_preset_name").get_text().strip()
        if not preset_name:
            self.status.set_label("Enter a preset name.")
            return
        quality = ("128", "192", "256", "320", "best")[getattr(self, f"{name}_quality").get_selected()]
        try:
            preset = build_preset(self.format, quality, self.cover, self.metadata, self.downloader.song_dir)
        except ValueError as error:
            self.status.set_label(str(error))
            return
        stored = self.downloader.settings.get("presets", {})
        presets = dict(stored) if isinstance(stored, dict) else {}
        presets[preset_name] = preset
        if not self.downloader.save_settings({"presets": presets}):
            self.status.set_label("Could not save preset.")
            return
        for page in ("download", "playlist"):
            dropdown = getattr(self, f"{page}_preset_list", None)
            if dropdown:
                dropdown.set_model(Gtk.StringList.new(self.preset_names()))
        self.status.set_label("Preset saved.")

    def apply_preset(self, name):
        if any(job.state in ("queued", "downloading") for job in self.queue.jobs):
            self.status.set_label("Wait for queued downloads before applying a preset.")
            return
        names = self.preset_names()
        selected = getattr(self, f"{name}_preset_list").get_selected()
        if selected == 0 or selected >= len(names):
            self.status.set_label("Choose a preset.")
            return
        try:
            stored = self.downloader.settings["presets"][names[selected]]
            preset = build_preset(stored["format"], stored["quality"], stored["cover"], stored["metadata"], stored["folder"])
        except (KeyError, TypeError, ValueError) as error:
            self.status.set_label(f"Could not apply preset: {error}")
            return
        if not self.downloader.save_settings({"download_folder": preset["folder"]}):
            self.status.set_label("Could not save the preset's download folder.")
            return
        self.downloader.song_dir = preset["folder"]
        self.folder_label.set_label(preset["folder"])
        selected_format = next((index for index, value in enumerate(("flac", "wav", "m4a", "vorbis", "mp3")) if value == preset["format"]), 2)
        for page in ("download", "playlist"):
            getattr(self, f"{page}_format").set_selected(selected_format)
            getattr(self, f"{page}_quality").set_selected(("128", "192", "256", "320", "best").index(preset["quality"]))
            getattr(self, f"{page}_cover").set_active(preset["cover"])
            getattr(self, f"{page}_metadata").set_active(preset["metadata"])
        self.status.set_label("Preset applied.")

    def option_changed(self, widget, name, value):
        setattr(self, value, widget.get_active())
        other_page = "playlist" if name == "download" else "download"
        peer = getattr(self, f"{other_page}_{value}", None)
        if peer and peer.get_active() != widget.get_active():
            peer.set_active(widget.get_active())

    def format_changed(self, dropdown, _param, name, formats):
        selected = dropdown.get_selected()
        if selected >= len(formats):
            return
        self.format = formats[selected]
        other_page = "playlist" if name == "download" else "download"
        peer = getattr(self, f"{other_page}_format", None)
        if peer and peer.get_selected() != selected:
            peer.set_selected(selected)

    def paste(self, name):
        clipboard = self.window.get_clipboard()
        def complete(clip, result):
            try:
                text = clip.read_text_finish(result)
                if text:
                    self.inputs[name].set_text(text.strip())
                    self.fetch_info(name)
            except GLib.Error as exc:
                self.status.set_label(str(exc))
        clipboard.read_text_async(None, complete)

    def fetch_info(self, name):
        url = self.inputs[name].get_text().strip()
        if not is_valid_youtube_url(url):
            self.status.set_label("Enter a valid YouTube URL.")
            return
        self.preview_generation[name] += 1
        generation = self.preview_generation[name]
        self.status.set_label("Loading video information…")
        if self.preview_active[name]:
            self.preview_pending[name] = (url, generation)
            return
        self._start_preview(name, url, generation)

    def _start_preview(self, name, url, generation):
        self.preview_active[name] = True
        def run():
            try:
                result = self.downloader.get_video_info(url, playlist=(name == "playlist"))
            except Exception as exc:
                result = {"success": False, "error": str(exc)}
            if not self.closing:
                GLib.idle_add(self._preview_finished, name, url, generation, result)
        self.preview_workers.submit(run)

    def _preview_finished(self, name, url, generation, result):
        if self.closing:
            return False
        self.preview_active[name] = False
        if generation == self.preview_generation[name]:
            self.show_info(name, url, generation, result)
        pending = self.preview_pending[name]
        self.preview_pending[name] = None
        if pending:
            self._start_preview(name, *pending)
        return False

    def show_info(self, name, url, generation, result):
        if self.closing or generation != self.preview_generation[name] or self.inputs[name].get_text().strip() != url:
            return False
        if result.get("success"):
            data = result["data"]
            text = f"{data.get('title', 'Unknown')}\n{data.get('author', 'Unknown')}  ·  {data.get('duration', 'Unknown')}  ·  {data.get('upload_date', '')}\n\n{data.get('description', '')}"
            self.cards[name][1].set_label(text)
            if name == "playlist":
                self.playlist_preview_url = url
                child = self.playlist_tracks.get_first_child()
                while child:
                    next_child = child.get_next_sibling()
                    self.playlist_tracks.remove(child)
                    child = next_child
                self.playlist_checks = []
                for track in data.get("tracks", []):
                    check = Gtk.CheckButton(label=f"{track['title']}  ·  {track['duration']}", active=True)
                    self.playlist_tracks.append(check)
                    self.playlist_checks.append((track["position"], check))
            self.cards[name][0].set_visible(True)
            self.status.set_label("Ready")
        else:
            self.status.set_label("Could not load information: " + result.get("error", "Unknown error"))
        return False

    def start_download(self, name, url=None, fmt=None):
        url = (url or self.inputs[name].get_text()).strip()
        if not is_valid_youtube_url(url):
            self.status.set_label("Enter a valid YouTube URL.")
            return
        if name == "playlist" and self.playlist_preview_url and self.playlist_preview_url != url:
            self.status.set_label("Preview the new playlist before downloading.")
            return
        self.navigate(name)
        quality = ("128", "192", "256", "320", "best")[getattr(self, f"{name}_quality").get_selected()]
        if fmt in {"flac", "wav"}:
            quality = "best"
        options = {"cover": self.cover, "metadata": self.metadata, "quality": quality, "organize_files": self.downloader.settings.get("organize_files", True)}
        if getattr(self, f"{name}_subtitles").get_active():
            try:
                options["subtitle_languages"] = parse_subtitle_languages(getattr(self, f"{name}_subtitle_languages").get_text())
            except ValueError as error:
                self.status.set_label(str(error))
                return
        scheduled_at = None
        schedule_text = self.schedule_inputs[name].get_text().strip()
        if schedule_text:
            try:
                scheduled_at = datetime.strptime(schedule_text, "%Y-%m-%d %H:%M").timestamp()
            except (ValueError, OverflowError, OSError):
                self.status.set_label("Enter a valid local time in YYYY-MM-DD HH:MM format.")
                return
            if scheduled_at <= time.time():
                self.status.set_label("Choose a future start time.")
                return
        if name == "playlist" and self.playlist_preview_url == url and self.playlist_checks:
            selected = [position for position, check in self.playlist_checks if check.get_active()]
            if not selected:
                self.status.set_label("Select at least one playlist track.")
                return
            options["playlist_items"] = selected
        self.queue.add(url, fmt or self.format, options, name == "playlist", scheduled_at=scheduled_at)
        self.status.set_label("Added to download queue." + (" Lossless re-download uses Best quality." if fmt in {"flac", "wav"} else ""))
        self.refresh_queue()
        self.start_next_job()

    def refresh_queue(self):
        for name, queue_list in self.queue_lists.items():
            rows = self.queue_rows[name]
            jobs = set(self.queue.jobs)
            for old_job in set(rows) - jobs:
                queue_list.remove(rows.pop(old_job)[0])
            empty = self.queue_empty.get(name)
            if not jobs:
                if empty is None:
                    empty = label("No downloads queued.", "muted")
                    queue_list.append(empty)
                    self.queue_empty[name] = empty
                continue
            if empty is not None:
                queue_list.remove(empty)
                del self.queue_empty[name]
            previous = None
            for job in self.queue.jobs:
                description = job.state.capitalize()
                if job.state == "queued" and job.scheduled_at and job.scheduled_at > time.time():
                    description = "Scheduled for " + datetime.fromtimestamp(job.scheduled_at).strftime("%Y-%m-%d %H:%M")
                if job.state == "downloading" and job.cancel_event.is_set():
                    description = "Cancelling…"
                if job.state == "failed":
                    description += ": " + str(job.result.get("error", "Unknown error"))
                signature = (description, job.cancel_event.is_set())
                if job not in rows or rows[job][1] != signature:
                    if job in rows:
                        queue_list.remove(rows[job][0])
                    row = box(False, 8)
                    text = label(job.url + "\n" + description, "muted", True)
                    text.set_hexpand(True)
                    row.append(text)
                    if job.state in ("queued", "downloading") and not job.cancel_event.is_set():
                        row.append(button("Cancel", lambda _b, j=job: self.cancel_job(j)))
                    elif job.state == "failed":
                        row.append(button("Retry", lambda _b, j=job: self.retry_job(j)))
                    queue_list.append(row)
                    rows[job] = (row, signature)
                row = rows[job][0]
                if row.get_prev_sibling() is not previous:
                    queue_list.reorder_child_after(row, previous)
                previous = row

    def remove_finished_jobs(self):
        removed = self.queue.remove_finished()
        self.status.set_label(f"Removed {removed} finished download(s) from the queue.")
        self.refresh_queue()

    def cancel_job(self, job):
        if self.queue.cancel(job):
            self.refresh_queue()

    def retry_job(self, job):
        if self.queue.retry(job):
            self.refresh_queue()
            self.start_next_job()

    def poll_scheduled_jobs(self):
        if self.closing:
            return False
        self.start_next_job()
        return True

    def start_next_job(self):
        candidate = self.queue.start_next()
        if candidate is None:
            return
        job: DownloadJob = candidate
        duplicate = None if job.playlist else find_duplicate(job.url, self.downloader.get_download_history())
        if duplicate:
            self.refresh_queue()
            dialog = Adw.MessageDialog(transient_for=self.window, heading="Already downloaded", body="This video is already in your history:\n" + duplicate["file_path"])
            dialog.add_response("skip", "Skip")
            dialog.add_response("download", "Download Again")
            dialog.set_default_response("skip")
            dialog.set_close_response("skip")
            def respond(_dialog, response):
                if self.closing or self.queue.active is not job:
                    return
                if response == "download":
                    self.run_job(job)
                else:
                    self.queue.finish(job, {"success": False, "cancelled": True})
                    self.status.set_label("Existing file: " + duplicate["file_path"])
                    self.refresh_queue()
                    self.start_next_job()
            dialog.connect("response", respond)
            dialog.present()
            return
        self.run_job(job)

    def run_job(self, job):
        # Progress is shared by the downloader, so discard the previous job's updates.
        list(self.downloader.process_progress_queue())
        name = "playlist" if job.playlist else "download"
        progress, bar, status = self.progress_widgets[name]
        progress.set_visible(True)
        bar.set_fraction(0)
        bar.set_text("0%")
        status.set_label("Starting download…")
        self.refresh_queue()
        def run():
            try:
                options = dict(job.options, _cancel_event=job.cancel_event)
                result = self.downloader.download_audio(job.url, job.format, options, playlist=job.playlist)
            except Exception as exc:
                result = {"success": False, "error": str(exc)}
            if not self.closing:
                GLib.idle_add(self.download_finished, job, result)
        self.workers.submit(run)
        GLib.timeout_add(150, self.poll_progress, job)

    def poll_progress(self, job: DownloadJob):
        if self.closing or self.queue.active is not job:
            return False
        messages = list(self.downloader.process_progress_queue())
        latest = messages[-1] if messages else None
        if latest:
            name = "playlist" if job.playlist else "download"
            _, bar, text = self.progress_widgets[name]
            fraction = max(0, min(1, latest["percent"] / 100))
            bar.set_fraction(fraction)
            bar.set_text(f"{fraction:.0%}")
            text.set_label(latest["status"] + "\n" + latest["details"])
        return True

    def download_finished(self, job, result):
        if self.closing:
            return False
        self.queue.finish(job, result)
        name = "playlist" if job.playlist else "download"
        _, bar, status = self.progress_widgets[name]
        if result.get("success"):
            bar.set_fraction(1)
            bar.set_text("100%")
            message = result.get("message", "Download completed successfully.")
            self.refresh_history()
        elif result.get("cancelled"):
            message = "Download cancelled."
            if result.get("completed_count"):
                message += f" {result['completed_count']} track(s) completed."
                self.refresh_history()
        else:
            message = "Download failed: " + str(result.get("error", "Unknown error"))
            if result.get("completed_count"):
                message += f" {result['completed_count']} track(s) completed."
                self.refresh_history()
        if result.get("history_warning"):
            warning = ("History could not be saved. Downloaded files are still available; "
                       "history changes remain in memory for this session. Check access to "
                       f"{self.downloader.store.history_path}. If the file is invalid, back it up "
                       "and restore a valid history file before restarting the application.")
            dialog = Adw.MessageDialog(transient_for=self.window, heading="History was not saved", body=warning)
            dialog.add_response("ok", "OK")
            dialog.present()
            message += " History could not be saved."
        status.set_label(message)
        self.status.set_label(message)
        self.refresh_queue()
        self.start_next_job()
        return False

    def make_history_page(self):
        page = self.page("history", "Download History")
        controls = box(False, 8)
        self.history_search = Gtk.SearchEntry(placeholder_text="Search history…", hexpand=True)
        self.history_search.connect("search-changed", lambda *_: self.refresh_history())
        controls.append(self.history_search)
        filters = Gtk.DropDown.new_from_strings(["All", "M4A", "MP3", "Ogg Vorbis", "FLAC", "WAV"])
        filters.connect("notify::selected", self.change_filter)
        controls.append(filters)
        controls.append(button("Clear History", self.confirm_clear))
        page.append(controls)
        self.history_list = box(spacing=10)
        page.append(self.history_list)

    def change_filter(self, dropdown, _param):
        self.history_filter = ["All", "M4A", "MP3", "VORBIS", "FLAC", "WAV"][dropdown.get_selected()]
        self.refresh_history()

    def refresh_history(self):
        if not hasattr(self, "history_list"):
            return
        while child := self.history_list.get_first_child():
            self.history_list.remove(child)
        query = self.history_search.get_text().lower().strip()
        history = [item for item in self.downloader.get_download_history() if query in (str(item.get("title", "")) + " " + str(item.get("author", ""))).lower() and (self.history_filter == "All" or str(item.get("format", "")).upper() == self.history_filter)]
        if not history:
            self.history_list.append(label("No downloads found", "muted"))
        for item in history:
            card = box(False, 12, "card")
            text = box(spacing=5)
            text.set_hexpand(True)
            title = label(item.get("title", "Unknown"), "card-title")
            title.set_ellipsize(Pango.EllipsizeMode.END)
            text.append(title)
            text.append(label(" · ".join(str(item.get(k, "Unknown")) for k in ("duration", "format", "size", "timestamp")), "muted"))
            card.append(text)
            if item.get("url"):
                card.append(button("Re-download", lambda _b, i=item: self.start_download("download", i["url"], i.get("format", "m4a"))))
            if item.get("file_path"):
                card.append(button("Play", lambda _b, p=item["file_path"]: self.open_path(p)))
                card.append(button("Show", lambda _b, p=item["file_path"]: self.open_path(p, True)))
            self.history_list.append(card)

    def confirm_clear(self, _button):
        dialog = Adw.MessageDialog(transient_for=self.window, heading="Clear download history?", body="This removes the history list, but keeps your downloaded files.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("clear", "Clear History")
        dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self.clear_history)
        dialog.present()

    def clear_history(self, _dialog, response):
        if response == "clear":
            self.status.set_label("Clearing history…")
            def clear():
                saved = self.downloader.clear_download_history()
                if not self.closing:
                    GLib.idle_add(finished, saved)
            def finished(saved):
                if self.closing:
                    return False
                self.status.set_label("History cleared." if saved else "Could not save history; existing history on disk was preserved.")
                self.refresh_history()
                return False
            self.workers.submit(clear)

    def make_preferences_page(self):
        page = self.page("preferences", "Preferences")
        card = self.card(page, "Appearance")
        row = box(False, 8)
        for title, theme in [("Light", "light"), ("Dark", "dark"), ("Auto", "system")]:
            row.append(button(title, lambda _b, t=theme: self.set_theme(t)))
        card.append(row)
        card = self.card(page, "Download preferences")
        for title, key in [("Download cover art", "download_cover"), ("Add metadata", "add_metadata"), ("High quality audio", "high_quality"), ("Organize playlists in subfolders", "organize_files")]:
            row = box(False, 12)
            text = label(title)
            text.set_hexpand(True)
            row.append(text)
            switch = Gtk.Switch(active=self.downloader.settings.get(key, key != "high_quality"), valign=Gtk.Align.CENTER)
            switch.connect("notify::active", self.save_switch, key)
            row.append(switch)
            card.append(row)

    def save_switch(self, switch, _param, key):
        active = switch.get_active()
        previous = self.downloader.settings.get(key, key != "high_quality")
        if active == previous:
            return
        if not self.downloader.save_settings({key: active}):
            switch.set_active(previous)
            self.status.set_label("Could not save preferences.")
            return
        if key == "high_quality":
            quality_index = 4 if self.format in {"flac", "wav"} else (2 if active else 1)
            for page in ("download", "playlist"):
                getattr(self, f"{page}_quality").set_selected(quality_index)
        option = {"download_cover": "cover", "add_metadata": "metadata"}.get(key)
        if option:
            getattr(self, "download_" + option).set_active(active)

    def set_theme(self, theme):
        if not self.downloader.save_settings({"theme": theme}):
            self.status.set_label("Could not save appearance.")
            return
        self.apply_theme(theme)

    def make_folder_page(self):
        page = self.page("folder", "Download Folder")
        card = self.card(page, "Save audio to")
        self.folder_label = label(self.downloader.song_dir, "folder-path", True)
        card.append(self.folder_label)
        row = box(False, 10)
        row.append(button("Change Folder", self.choose_folder, "primary-action"))
        row.append(button("Open Folder", lambda _b: self.open_path(self.downloader.song_dir)))
        card.append(row)
        info = self.card(page, "Information")
        info.append(label("All downloaded audio files are saved to this folder. You can change the location at any time.", "muted", True))

    def choose_folder(self, _button):
        if self.queue.has_pending_jobs():
            self.status.set_label("Wait for queued downloads to finish before changing the folder.")
            return
        dialog = Gtk.FileChooserNative(title="Choose download folder", transient_for=self.window, action=Gtk.FileChooserAction.SELECT_FOLDER, accept_label="Select", cancel_label="Cancel")
        def response(chooser, result):
            if result == Gtk.ResponseType.ACCEPT:
                if self.queue.has_pending_jobs():
                    self.status.set_label("Wait for queued downloads to finish before changing the folder.")
                    chooser.destroy()
                    return
                selected = chooser.get_file()
                path = selected.get_path() if selected else None
                if path:
                    if self.downloader.save_settings({"download_folder": path}):
                        self.downloader.song_dir = path
                        self.folder_label.set_label(path)
                    else:
                        self.status.set_label("Could not save the download folder.")
            chooser.destroy()
        dialog.connect("response", response)
        dialog.show()

    def open_path(self, path, reveal=False):
        try:
            if not isinstance(path, str) or not path:
                raise ValueError("Invalid path")
            root = os.path.realpath(self.downloader.song_dir, strict=True)
            target = os.path.realpath(path, strict=True)
            if not os.path.isdir(root) or os.path.commonpath([root, target]) != root:
                raise ValueError("Path outside the download folder")
        except (OSError, ValueError, TypeError):
            self.status.set_label("File or folder is unavailable or outside the download folder.")
            return
        result = open_file(target, reveal=reveal)
        if not result.get("success"):
            self.status.set_label("Could not open: " + result.get("error", "Unknown error"))

    def make_about_page(self):
        page = self.page("about", "About")
        card = self.card(page, "YouTube Audio Downloader")
        card.append(label("Extract high-quality audio from YouTube videos and playlists in M4A or MP3 format, with cover art and metadata.", "muted", True))
        card.append(label("Native desktop edition", "card-title"))
