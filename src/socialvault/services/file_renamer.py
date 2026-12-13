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
    """Normaliza una publicación y reúne todos sus medios desde carpetas antiguas."""
    if not path:
        return path
    source = Path(path)
    if not source.is_file() or source.suffix.lower() in MEDIA_EXCLUDED:
        return str(source) if source.exists() else path

    normalized_title = normalize_title(title) or post_id
    folder_name = publication_folder(normalized_title, post_id)
    clean_id = safe_filename(post_id, max_length=50)
    current_parent = source.parent

    # Las carpetas de publicación se identifican por el ID. Aunque la base de
    # datos ya apunte a la carpeta nueva, puede quedar una carpeta hermana
    # antigua con otros vídeos/imágenes que la migración previa no trasladó.
    if current_parent.name.endswith(f"[{clean_id}]"):
        root = current_parent.parent
    else:
        root = current_parent
    folder = root / folder_name
    folder.mkdir(parents=True, exist_ok=True)

    old_folders = [
        candidate for candidate in root.iterdir()
        if candidate.is_dir()
        and candidate.name.endswith(f"[{clean_id}]")
        and candidate != folder
    ]
    source_is_in_publication_folder = current_parent.name.endswith(f"[{clean_id}]")

    entries: list[Path] = []
    if source_is_in_publication_folder:
        entries.extend(list(current_parent.iterdir()))
    else:
        entries.append(source)
    for old_folder in old_folders:
        entries.extend(list(old_folder.iterdir()))
    # Incluye el contenido de destino para corregir nombres de medios secundarios
    # que ya se hubieran trasladado en una ejecución anterior.
    entries.extend(list(folder.iterdir()))

    migrated_source = None
    seen: set[Path] = set()
    for entry in entries:
        if entry in seen or not entry.is_file():
            continue
        seen.add(entry)
        suffix = entry.suffix.lower()
        if suffix in {".txt", ".html"}:
            destination = folder / entry.name
            if entry != destination:
                if destination.exists():
                    destination = _unique_target(folder, entry.name, entry)
                shutil.move(str(entry), str(destination))
            continue
        if suffix in MEDIA_EXCLUDED:
            continue

        target = _move_one_media(entry, folder, normalized_title, post_id)
        if entry == source:
            migrated_source = target

    # Elimina únicamente carpetas antiguas que hayan quedado vacías.
    for old_folder in old_folders:
        try:
            old_folder.rmdir()
        except OSError:
            # Conserva cualquier archivo parcial/auxiliar no migrado.
            pass
    if source_is_in_publication_folder and current_parent != folder:
        try:
            current_parent.rmdir()
        except OSError:
            pass

    if migrated_source is not None:
        return str(migrated_source)
    expected = folder / publication_filename(normalized_title, post_id, source.suffix)
    if expected.exists():
        return str(expected)
    # Si el archivo principal se renombró previamente con sufijo por colisión,
    # devuelve la ruta de ese archivo en el destino.
    for candidate in folder.glob(f"{Path(publication_filename(normalized_title, post_id, source.suffix)).stem}*{source.suffix}"):
        if candidate.is_file():
            return str(candidate)
    return str(source) if source.exists() else path
