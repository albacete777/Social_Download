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
            # Conserva ambos sidecars si colisionan; nunca descarta metadatos antiguos.
            preserved = _unique_target(folder, old_metadata.name, old_metadata)
            old_metadata.rename(preserved)
        else:
            old_metadata.rename(new_metadata)

    _update_metadata(new_metadata, target, title)
    return target


def _folder_matches_post(folder: Path, clean_id: str) -> bool:
    if not folder.is_dir():
        return False
    if folder.name.endswith(f"[{clean_id}]"):
        return True
    # Legacy folders did not always include the ID in their directory name.
    # Only treat one as a publication folder when its contents identify this post.
    try:
        for item in folder.iterdir():
            if item.is_file() and clean_id in item.name:
                return True
            if item.is_file() and item.suffix.lower() == ".json":
                try:
                    payload = json.loads(item.read_text(encoding="utf-8"))
                    if str(payload.get("id", "")) == clean_id:
                        return True
                except (OSError, ValueError, TypeError):
                    pass
    except OSError:
        return False
    return False


def rename_download(path: str | Path | None, title: str | None, post_id: str) -> str | None:
    """Normaliza una publicación y recupera medios incluso si la ruta principal quedó obsoleta."""
    if not path:
        return path
    source = Path(path)
    if source.exists() and (not source.is_file() or source.suffix.lower() in MEDIA_EXCLUDED):
        return str(source)

    normalized_title = normalize_title(title) or post_id
    folder_name = publication_folder(normalized_title, post_id)
    clean_id = safe_filename(post_id, max_length=50)
    current_parent = source.parent

    # Si el registro apunta a un archivo que ya no existe, aun podemos recuperar
    # la carpeta si sus nombres o sidecars confirman que pertenece a esta publicación.
    parent_is_post_folder = _folder_matches_post(current_parent, clean_id)
    root = current_parent.parent if parent_is_post_folder else current_parent
    folder = root / folder_name
    folder.mkdir(parents=True, exist_ok=True)

    old_folders = [
        candidate for candidate in root.iterdir()
        if candidate.is_dir()
        and candidate != folder
        and _folder_matches_post(candidate, clean_id)
    ]

    entries: list[Path] = []
    if parent_is_post_folder:
        entries.extend(list(current_parent.iterdir()))
    elif source.is_file():
        entries.append(source)
    for old_folder in old_folders:
        entries.extend(list(old_folder.iterdir()))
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

    for old_folder in set(old_folders + ([current_parent] if parent_is_post_folder else [])):
        try:
            old_folder.rmdir()
        except OSError:
            pass

    if migrated_source is not None:
        return str(migrated_source)
    expected = folder / publication_filename(normalized_title, post_id, source.suffix)
    if expected.exists():
        return str(expected)
    # Si el archivo principal desapareció, apunta a cualquier medio recuperado
    # de la publicación para que SQLite deje de conservar una ruta obsoleta.
    recovered = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() not in MEDIA_EXCLUDED
    )
    if recovered:
        return str(recovered[0])
    return str(source) if source.exists() else path
