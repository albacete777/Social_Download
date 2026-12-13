import sys
import json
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



def test_safe_filename_decodes_html_entities_and_preserves_entity_letters(tmp_path):
    from socialvault.utils.validators import safe_filename

    assert safe_filename("*&#x69;ve me and I'll make you anonymous") == "_ive me and I'll make you anonymous"
    assert safe_filename("xylophone") == "xylophone"


def test_rename_download_repairs_legacy_encoded_title_and_moves_old_folder(tmp_path):
    from socialvault.utils.validators import safe_filename

    old_folder = tmp_path / "_&#____ve me [video123]"
    old_folder.mkdir()
    old_media = old_folder / "_&#____ve me [video123].mp4"
    old_media.write_bytes(b"video")
    (old_folder / old_media.with_suffix(".json").name).write_text(
        '{"title": "*&#x69;ve me", "filename": "old.mp4"}', encoding="utf-8"
    )
    (old_folder / "descripcion.txt").write_text("Descripción", encoding="utf-8")
    repaired = Path(rename_download(old_media, "*&#x69;ve me", "video123"))

    assert repaired.parent.name == "_ive me [video123]"
    assert repaired.name == "_ive me [video123].mp4"
    assert repaired.read_bytes() == b"video"
    assert (repaired.parent / "descripcion.txt").read_text(encoding="utf-8") == "Descripción"
    metadata = json.loads(repaired.with_suffix(".json").read_text(encoding="utf-8"))
    assert metadata["title"] == "*ive me"

def test_rename_download_moves_all_media_from_legacy_publication_folder(tmp_path):
    old_folder = tmp_path / "Old broken title [post42]"
    old_folder.mkdir()
    primary = old_folder / "Old broken title [post42].mp4"
    secondary = old_folder / "Old broken title [post42].jpg"
    primary.write_bytes(b"video")
    secondary.write_bytes(b"thumbnail")
    (old_folder / primary.with_suffix(".json").name).write_text(
        '{"title": "Old broken title", "filename": "old.mp4"}', encoding="utf-8"
    )
    (old_folder / "descripcion.txt").write_text("Descripción", encoding="utf-8")
    (old_folder / "pagina.html").write_text("<html></html>", encoding="utf-8")

    renamed = Path(rename_download(primary, "Correct title", "post42"))
    new_folder = tmp_path / "Correct title [post42]"

    assert renamed == new_folder / "Correct title [post42].mp4"
    assert renamed.read_bytes() == b"video"
    assert (new_folder / "Correct title [post42].jpg").read_bytes() == b"thumbnail"
    assert (new_folder / "descripcion.txt").read_text(encoding="utf-8") == "Descripción"
    assert (new_folder / "pagina.html").exists()
    assert not old_folder.exists()
    metadata = json.loads(renamed.with_suffix(".json").read_text(encoding="utf-8"))
    assert metadata["filename"] == renamed.name
    assert metadata["path"] == str(renamed)

def test_rename_download_collects_leftovers_from_sibling_legacy_folder(tmp_path):
    new_folder = tmp_path / "Correct title [post77]"
    new_folder.mkdir()
    already_migrated = new_folder / "Correct title [post77].mp4"
    already_migrated.write_bytes(b"main video")

    old_folder = tmp_path / "Broken title [post77]"
    old_folder.mkdir()
    leftover = old_folder / "Broken title [post77].webm"
    leftover.write_bytes(b"second video")
    (old_folder / "Broken title [post77].json").write_text(
        '{"title": "Broken title", "filename": "old.webm"}', encoding="utf-8"
    )
    (old_folder / "descripcion.txt").write_text("Descripción antigua", encoding="utf-8")

    result = Path(rename_download(already_migrated, "Correct title", "post77"))

    assert result == already_migrated
    assert (new_folder / "Correct title [post77].webm").read_bytes() == b"second video"
    assert (new_folder / "descripcion.txt").read_text(encoding="utf-8") == "Descripción antigua"
    assert not old_folder.exists()



def test_rename_download_recovers_folder_when_database_primary_path_is_missing(tmp_path):
    old_folder = tmp_path / "Broken title [post99]"
    old_folder.mkdir()
    leftover = old_folder / "randomly-named-image.jpg"
    leftover.write_bytes(b"image")
    stale_primary_path = old_folder / "missing-primary.mp4"

    recovered = Path(rename_download(stale_primary_path, "Correct title", "post99"))
    new_folder = tmp_path / "Correct title [post99]"

    assert recovered == new_folder / "Correct title [post99].jpg"
    assert recovered.read_bytes() == b"image"
    assert not old_folder.exists()
