import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.services.file_renamer import publication_filename, publication_folder, rename_download


def test_publication_filename_and_folder_use_title_and_id():
    assert publication_filename("Mi vídeo: prueba", "abc123", ".mp4") == "Mi vídeo_ prueba [abc123].mp4"
    assert publication_folder("Mi vídeo: prueba", "abc123") == "Mi vídeo_ prueba [abc123]"


def test_rename_download_moves_media_and_sidecar_into_publication_folder(tmp_path):
    old = tmp_path / "abc123.mp4"
    old.write_bytes(b"video")
    sidecar = tmp_path / "abc123.json"
    sidecar.write_text('{"filename": "abc123.mp4"}', encoding="utf-8")

    renamed = Path(rename_download(old, "Título de publicación", "abc123"))

    assert renamed.name == "Título de publicación [abc123].mp4"
    assert renamed.parent.name == "Título de publicación [abc123]"
    assert renamed.read_bytes() == b"video"
    assert not old.exists()
    assert not sidecar.exists()
    metadata = renamed.with_suffix(".json").read_text(encoding="utf-8")
    assert '"filename": "Título de publicación [abc123].mp4"' in metadata
    assert str(renamed) in metadata


def test_rename_download_is_idempotent(tmp_path):
    first = Path(rename_download(tmp_path / "old.mp4", "Post", "id")) if False else None
    folder = tmp_path / "Post [id]"
    folder.mkdir()
    media = folder / "Post [id].mp4"
    media.write_bytes(b"video")

    renamed = Path(rename_download(media, "Post", "id"))

    assert renamed == media
    assert list(tmp_path.iterdir()) == [folder]
