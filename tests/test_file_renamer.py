import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.services.file_renamer import publication_filename, rename_download


def test_publication_filename_uses_title_and_id():
    assert publication_filename("Mi vídeo: prueba", "abc123", ".mp4") == "Mi vídeo_ prueba [abc123].mp4"


def test_rename_download_preserves_extension_and_updates_sidecar(tmp_path):
    old = tmp_path / "abc123.mp4"
    old.write_bytes(b"video")
    sidecar = tmp_path / "abc123.json"
    sidecar.write_text('{"filename": "abc123.mp4"}', encoding="utf-8")

    renamed = Path(rename_download(old, "Título de publicación", "abc123"))

    assert renamed.name == "Título de publicación [abc123].mp4"
    assert renamed.read_bytes() == b"video"
    assert not old.exists()
    assert not sidecar.exists()
    assert '"filename": "Título de publicación [abc123].mp4"' in renamed.with_suffix(".json").read_text(encoding="utf-8")
