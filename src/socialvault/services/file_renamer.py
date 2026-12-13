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


def rename_download(path: str | Path | None, title: str | None, post_id: str) -> str | None:
    """Normaliza título y migra archivos/carpetas antiguas sin crear carpetas anidadas."""
    if not path:
        return path
    source = Path(path)
    if not source.is_file() or source.suffix.lower() in MEDIA_EXCLUDED:
        return str(source) if source.exists() else path

    normalized_title = normalize_title(title)
    folder_name = publication_folder(normalized_title, post_id)
    expected_folder = source.parent
    clean_id = safe_filename(post_id, max_length=50)

    # Las versiones anteriores ya guardaban el ID al final de la carpeta.
    # En ese caso, la carpeta nueva debe ser hermana, no hija de la antigua.
    if source.parent.name.endswith(f"[{clean_id}]"):
        root = source.parent.parent
    else:
        root = source.parent
    folder = root / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / publication_filename(normalized_title, post_id, source.suffix)
    old_metadata = source.with_suffix(".json")
    new_metadata = target.with_suffix(".json")

    if source != target:
        if target.exists() and target.stat().st_size > 0:
            source.unlink()
        else:
            if target.exists():
                target.unlink()
            source.rename(target)

    if old_metadata.exists() and old_metadata != new_metadata:
        if new_metadata.exists():
            old_metadata.unlink()
        else:
            old_metadata.rename(new_metadata)

    _update_metadata(new_metadata, target, normalized_title)

    # Conserva la descripción y la ficha local de Instagram al migrar una carpeta antigua.
    if source.parent != folder and source.parent.name.endswith(f"[{clean_id}]") and source.parent.exists():
        for sidecar in list(source.parent.iterdir()):
            if not sidecar.is_file():
                continue
            if sidecar.suffix.lower() in {".txt", ".html"}:
                destination = folder / sidecar.name
                if not destination.exists():
                    shutil.move(str(sidecar), str(destination))
        try:
            source.parent.rmdir()
        except OSError:
            pass

    return str(target)
