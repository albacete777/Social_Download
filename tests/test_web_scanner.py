import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.web.scanner import scan_library


def test_scanner_detects_creator_platform_type_and_sidecar_metadata(tmp_path):
    publication = (
        tmp_path / "TokinPrivacy" / "youtube" / "shorts"
        / "A short title [short123]"
    )
    publication.mkdir(parents=True)
    media = publication / "A short title [short123].mp4"
    media.write_bytes(b"video")
    media.with_suffix(".json").write_text(json.dumps({
        "id": "short123",
        "title": "A short title",
        "description": "A description",
        "original_url": "https://youtube.com/shorts/short123",
        "published_at": "20261214",
    }), encoding="utf-8")
    (publication / "miniatura.jpg").write_bytes(b"thumbnail")

    items = scan_library(tmp_path)

    assert len(items) == 1
    item = items[0]
    assert item["creator"] == "TokinPrivacy"
    assert item["platform"] == "youtube"
    assert item["content_type"] == "shorts"
    assert item["title"] == "A short title"
    assert item["id"] == "short123"
    assert item["description"] == "A description"
    assert item["thumbnail_url"].endswith("/miniatura.jpg")
    assert len(item["media"]) == 1
    assert item["media"][0]["kind"] == "video"


def test_scanner_ignores_unknown_folders_and_empty_publications(tmp_path):
    (tmp_path / "Creator" / "youtube" / "live").mkdir(parents=True)
    (tmp_path / "Creator" / "instagram" / "reels" / "empty [x]").mkdir(parents=True)
    assert scan_library(tmp_path) == []
