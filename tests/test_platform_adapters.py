import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.platforms.youtube import YouTubeAdapter
from socialvault.platforms.instagram import InstagramAdapter
from socialvault.platforms.tiktok import TikTokAdapter


class FakeYoutubeDL:
    calls = []

    def __init__(self, options):
        self.options = options

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_info(self, url, download=False):
        self.calls.append(url)
        if url.endswith("/shorts"):
            return {"entries": [
                {"id": "short-one", "url": "short-one", "ie_key": "Youtube", "title": "Short"}
            ]}
        return {
            "entries": [
                {"id": "one", "url": "one", "ie_key": "Youtube", "title": "Uno"},
                {"id": "two", "url": "two", "ie_key": "Youtube", "title": "Dos"},
                {"entries": [
                    {"id": "three", "url": "three", "ie_key": "Youtube", "title": "Tres"}
                ]},
            ]
        }


def test_youtube_adapter_lists_videos_and_shorts_and_builds_video_urls():
    FakeYoutubeDL.calls = []
    with patch("socialvault.platforms.ytdlp_adapter.YoutubeDL", FakeYoutubeDL):
        posts = YouTubeAdapter().list_posts("https://www.youtube.com/@creator")

    assert FakeYoutubeDL.calls == [
        "https://www.youtube.com/@creator/videos",
        "https://www.youtube.com/@creator/shorts",
    ]
    assert [post["title"] for post in posts] == ["Uno", "Dos", "Tres", "Short"]
    assert posts[0]["webpage_url"] == "https://www.youtube.com/watch?v=one"
    assert posts[-1]["webpage_url"] == "https://www.youtube.com/watch?v=short-one"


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
