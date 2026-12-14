import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from fastapi.testclient import TestClient
from socialvault.web.app import create_app


def _library(tmp_path):
    folder = tmp_path / "Creator" / "youtube" / "videos" / "A title [vid1]"
    folder.mkdir(parents=True)
    (folder / "A title [vid1].mp4").write_bytes(b"0123456789")
    return folder


def test_media_endpoint_supports_byte_ranges(tmp_path):
    _library(tmp_path)
    client = TestClient(create_app(tmp_path))
    response = client.get(
        "/media/Creator/youtube/videos/A%20title%20%5Bvid1%5D/A%20title%20%5Bvid1%5D.mp4",
        headers={"Range": "bytes=2-5"},
    )
    assert response.status_code == 206
    assert response.content == b"2345"
    assert response.headers["content-range"] == "bytes 2-5/10"


def test_media_endpoint_rejects_path_traversal(tmp_path):
    _library(tmp_path)
    client = TestClient(create_app(tmp_path))
    response = client.get("/media/../../etc/passwd")
    assert response.status_code == 404


def test_remote_library_requires_configured_token(tmp_path):
    _library(tmp_path)
    client = TestClient(create_app(tmp_path, access_token="a-long-test-token"))
    assert client.get("/").status_code == 401
    credentials = base64.b64encode(b"socialvault:a-long-test-token").decode()
    response = client.get("/", headers={"Authorization": f"Basic {credentials}"})
    assert response.status_code == 200


def test_standalone_html_matches_served_library():
    root = Path(__file__).parents[1]
    standalone = (root / "SocialVault-Library.html").read_text(encoding="utf-8")
    served = (root / "src/socialvault/web/static/library.html").read_text(encoding="utf-8")
    assert standalone == served

def test_web_api_hides_library_when_external_disk_is_not_mounted(tmp_path):
    _library(tmp_path)
    missing_mount = tmp_path / "not-a-mount"
    client = TestClient(create_app(tmp_path, require_mount=True, mountpoint=missing_mount))
    health = client.get("/api/health").json()
    assert health["storage_mounted"] is False
    assert health["library_available"] is False
    assert client.get("/api/library").json() == {"items": []}
