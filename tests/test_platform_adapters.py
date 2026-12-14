import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.platforms.youtube import YouTubeAdapter
from socialvault.platforms.instagram import InstagramAdapter
from socialvault.platforms.tiktok import TikTokAdapter


class FakeYoutubeDL:
    calls = []
    options_seen = []

    def __init__(self, options):
        self.options = options
        self.options_seen.append(options)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_info(self, url, download=False):
        self.calls.append(url)
        if url.endswith("/shorts"):
            entries = [
                {"id": "short", "url": "short", "ie_key": "Youtube", "title": "Short"}
            ]
        else:
            entries = [
                {"id": "one", "url": "one", "ie_key": "Youtube", "title": "Uno"},
                {"id": "two", "url": "two", "ie_key": "Youtube", "title": "Dos"},
                {"entries": [
                    {"id": "three", "url": "three", "ie_key": "Youtube", "title": "Tres"},
                ]},
            ]
        return {"playlist_count": 1001, "entries": entries}


def test_youtube_adapter_discovers_shorts_and_uploads_playlist():
    FakeYoutubeDL.calls = []
    FakeYoutubeDL.options_seen = []
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL", FakeYoutubeDL):
        posts = YouTubeAdapter().list_posts("https://www.youtube.com/@creator/videos")

    assert FakeYoutubeDL.calls == [
        "https://www.youtube.com/@creator/shorts",
        "https://www.youtube.com/@creator",
    ]
    assert [post["title"] for post in posts] == ["Short", "Uno", "Dos", "Tres"]
    assert posts[0]["webpage_url"] == "https://www.youtube.com/shorts/short"
    assert posts[0]["is_short"] is True
    assert posts[1]["webpage_url"] == "https://www.youtube.com/watch?v=one"
    assert posts[-1]["webpage_url"] == "https://www.youtube.com/watch?v=three"
    assert all(options["extract_flat"] is True for options in FakeYoutubeDL.options_seen)


def test_youtube_adapter_lists_shorts_tab_before_channel_root():
    adapter = YouTubeAdapter()
    assert adapter._listing_urls("https://www.youtube.com/@creator/shorts") == [
        "https://www.youtube.com/@creator/shorts",
        "https://www.youtube.com/@creator",
    ]


def test_non_youtube_adapters_preserve_profile_urls():
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL") as ydl:
        instance = ydl.return_value.__enter__.return_value
        instance.extract_info.return_value = {
            "entries": [{"id": "abc", "url": "https://www.tiktok.com/@creator/video/abc"}]
        }
        posts = TikTokAdapter().list_posts("https://www.tiktok.com/@creator")
    assert posts[0]["webpage_url"].endswith("/abc")


def test_instagram_adapter_strips_tracking_query_and_accepts_reels():
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL") as ydl:
        instance = ydl.return_value.__enter__.return_value
        instance.extract_info.return_value = {
            "entries": [{"id": "abc", "url": "https://www.instagram.com/reel/abc/"}]
        }
        posts = InstagramAdapter().list_posts(
            "https://www.instagram.com/creator/?gwpx=tracking-value"
        )
    assert instance.extract_info.call_args.args[0] == "https://www.instagram.com/creator/"
    assert posts[0]["webpage_url"] == "https://www.instagram.com/reel/abc/"


def test_instagram_adapter_accepts_optional_cookies_file(tmp_path):
    cookies = tmp_path / "instagram-cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL") as ydl:
        instance = ydl.return_value.__enter__.return_value
        instance.extract_info.return_value = {"entries": []}
        InstagramAdapter({"instagram_cookies_file": str(cookies)}).list_posts(
            "https://www.instagram.com/creator/"
        )
    assert ydl.call_args.args[0]["cookiefile"] == str(cookies.resolve())



def test_youtube_adapter_warns_when_playlist_count_is_truncated(caplog):
    FakeYoutubeDL.calls = []
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL", FakeYoutubeDL):
        posts = YouTubeAdapter().list_posts("https://www.youtube.com/@creator")

    assert len(posts) == 4
    assert "YouTube anuncia 1001 elementos" in caplog.text
