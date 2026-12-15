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


def test_scanner_never_reads_sidecar_symlink_outside_library(tmp_path):
    library = tmp_path / "library"
    publication = library / "Creator" / "youtube" / "videos" / "Fallback title [post123]"
    publication.mkdir(parents=True)
    media = publication / "video.mp4"
    media.write_bytes(b"video")
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps({
        "title": "PRIVATE OUTSIDE DATA",
        "description": "must not be exposed",
        "id": "secret-id",
    }), encoding="utf-8")
    try:
        media.with_suffix(".json").symlink_to(outside)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip("El sistema de archivos no permite crear enlaces simbólicos")

    items = scan_library(library)
    assert len(items) == 1
    assert items[0]["title"] == "Fallback title"
    assert items[0]["description"] == ""
    assert items[0]["id"] == "post123"


def test_scanner_skips_publication_directory_symlink_outside_library(tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    outside = tmp_path / "outside" / "Creator" / "youtube" / "videos" / "Secret [id]"
    outside.mkdir(parents=True)
    (outside / "Secret [id].mp4").write_bytes(b"private")
    link_parent = library / "Creator" / "youtube" / "videos"
    link_parent.mkdir(parents=True)
    try:
        (link_parent / "Secret [id]").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip("El sistema de archivos no permite crear enlaces simbólicos")
    assert scan_library(library) == []
