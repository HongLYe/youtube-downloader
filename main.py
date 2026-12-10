# ===========================================================================
# YouTube Audio Downloader — Entry Point
# ===========================================================================
import webview

from core import YouTubeAudioDownloader
from api.bridge import Api


def main():
    downloader = YouTubeAudioDownloader()
    api = Api(downloader)

    window = webview.create_window(
        "YouTube Audio Downloader",
        "ui/index.html",
        width=1200,
        height=700,
        resizable=True,
        min_size=(900, 600),
        text_select=False,
        confirm_close=False,
        background_color="#1a1a2e",
        frameless=True,
        draggable=True,
    )

    api.set_window(window)

    window.expose(
        api.get_video_info,
        api.download_audio,
        api.get_download_stats,
        api.get_download_history,
        api.clear_download_history,
        api.get_settings,
        api.save_settings,
        api.open_download_folder,
        api.change_download_folder,
        api.play_audio,
        api.show_in_folder,
        api.close_app,
        api.minimize_app,
        api.toggle_fullscreen,
    )

    webview.start(debug=False, http_server=False, private_mode=True)


if __name__ == "__main__":
    main()
