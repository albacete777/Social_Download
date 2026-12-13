import json
import shutil
from pathlib import Path

from ..utils.validators import normalize_title, safe_filename


MEDIA_EXCLUDED = {".json", ".txt", ".html", ".part", ".ytdl"}


def publication_filename(title: str | None, post_id: str, suffix: str) -> str:
    clean_title = safe_filename(normalize_title(title) or post_id, max_length=150)
    clean_id = safe_filename(post_id, max_length=50)
    return f"{clean_title} [{clean_id}]{suffix}"


def publication_folder(title: str | None, post_id: str) -> str:
    clean_title = safe_filename(normalize_title(title) or post_id, max_length=150)
    clean_id = safe_filename(post_id, max_length=50)
    return f"{clean_title} [{clean_id}]"


def _update_metadata(path: Path, target: Path, title: str | None) -> None:
    if not path.exists():
        return
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["title"] = normalize_title(title or payload.get("title"))
        payload["filename"] = target.name
        payload["path"] = str(target)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, ValueError, TypeError):
        # No se pierde el multimedia si el JSON está dañado.
        pass


def _unique_target(folder: Path, filename: str, source: Path) -> Path:
    target = folder / filename
    if target == source or not target.exists():
        return target
    if target.is_file() and source.is_file() and target.stat().st_size == source.stat().st_size:
        # Mismo tamaño no garantiza que sea el mismo contenido: no borrar ninguno.
        pass
    stem, suffix = target.stem, target.suffix
    number = 2
    while True:
        candidate = folder / f"{stem} ({number}){suffix}"
        if candidate == source or not candidate.exists():
            return candidate
        number += 1


def _move_one_media(source: Path, folder: Path, title: str, post_id: str) -> Path:
    target_name = publication_filename(title, post_id, source.suffix)
    target = _unique_target(folder, target_name, source)
    old_metadata = source.with_suffix(".json")
    new_metadata = target.with_suffix(".json")

    if source != target and source.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)

    if old_metadata.exists() and old_metadata != new_metadata:
        if new_metadata.exists():
            old_metadata.unlink()
        else:
            old_metadata.rename(new_metadata)

    _update_metadata(new_metadata, target, title)
    return target


def rename_download(path: str | Path | None, title: str | None, post_id: str) -> str | None:
    """Normaliza una publicación y migra todos los medios de su antigua carpeta."""
    if not path:
        return path
    source = Path(path)
    if not source.is_file() or source.suffix.lower() in MEDIA_EXCLUDED:
        return str(source) if source.exists() else path

    normalized_title = normalize_title(title) or post_id
    folder_name = publication_folder(normalized_title, post_id)
    clean_id = safe_filename(post_id, max_length=50)
    old_folder = source.parent

    # Si el archivo ya está en una carpeta identificada por su ID, migramos
    # todos sus archivos. Si está directamente en la carpeta del creador,
    # movemos solo este archivo para no mezclar publicaciones diferentes.
    is_publication_folder = old_folder.name.endswith(f"[{clean_id}]")
    root = old_folder.parent if is_publication_folder else old_folder
    folder = root / folder_name
    folder.mkdir(parents=True, exist_ok=True)

    if is_publication_folder:
        entries = list(old_folder.iterdir())
    else:
        entries = [source]

    migrated_source = None
    for entry in entries:
        if not entry.is_file():
            continue
        suffix = entry.suffix.lower()
        if suffix in {".txt", ".html"}:
            destination = folder / entry.name
            if entry != destination:
                if destination.exists():
                    # Conserva ambos archivos si ya había uno distinto con ese nombre.
                    destination = _unique_target(folder, entry.name, entry)
                shutil.move(str(entry), str(destination))
            continue
        if suffix in MEDIA_EXCLUDED:
            continue

        target = _move_one_media(entry, folder, normalized_title, post_id)
        if entry == source:
            migrated_source = target

    # Elimina únicamente carpetas antiguas que hayan quedado vacías.
    if is_publication_folder and old_folder != folder and old_folder.exists():
        try:
            old_folder.rmdir()
        except OSError:
            # Puede contener archivos parciales o auxiliares que no se deben borrar.
            pass

    if migrated_source is not None:
        return str(migrated_source)

    # La ruta de origen pudo haber sido un archivo que ya no existe tras una
    # migración previa; devuelve la ruta canónica si está disponible.
    expected = folder / publication_filename(normalized_title, post_id, source.suffix)
    return str(expected) if expected.exists() else (str(source) if source.exists() else path)
