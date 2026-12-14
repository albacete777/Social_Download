import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pytest
from socialvault.services.content_classifier import classify_content_type, content_folder


@pytest.mark.parametrize(
    ("platform", "url", "metadata", "expected"),
    [
        ("youtube", "https://www.youtube.com/shorts/abc", {}, "shorts"),
        ("youtube", "https://www.youtube.com/watch?v=abc", {"is_short": True}, "shorts"),
        ("youtube", "https://www.youtube.com/watch?v=abc", {}, "videos"),
        ("instagram", "https://www.instagram.com/reel/abc/", {}, "reels"),
        ("instagram", "https://www.instagram.com/p/abc/", {}, "publicaciones"),
        ("instagram", "https://www.instagram.com/tv/abc/", {}, "publicaciones"),
        ("tiktok", "https://www.tiktok.com/@creator/video/123", {}, "videos"),
    ],
)
def test_classifies_platform_content(platform, url, metadata, expected):
    assert classify_content_type(platform, url, metadata) == expected


def test_rejects_unknown_platform():
    with pytest.raises(ValueError, match="Plataforma"):
        classify_content_type("unknown", "https://example.com/item")


def test_content_folder_rejects_invalid_type():
    with pytest.raises(ValueError, match="Tipo de contenido"):
        content_folder("instagram", "stories")
