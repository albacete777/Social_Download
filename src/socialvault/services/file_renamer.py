import json
from pathlib import Path

from ..utils.validators import safe_filename


def publication_filename(title: str | None, post_id: str, suffix: str) -> str:
    clean_title = safe_filename(title or post_id, max_length=150)
    clean_id = safe_filename(post_id, max_length=50)
    return f"{clean_title} [{clean_id}]{suffix}"


def publication_folder(title: str | None, post_id: str) -> str:
    clean_title = safe_filename(title or post_id, max_length=150)
    clean_id = safe_filename(post_id, max_length=50)
    return f"{clean_title} [{clean_id}]"


def rename_download(path: str | Path | None, title: str | None, post_id: str) -> str | None:
    """Migra un archivo antiguo a su carpeta de publicación y le da un nombre legible."""
    if not path:
        return path
    source = Path(path)
    if not source.is_file() or source.suffix.lower() in {".json", ".part", ".ytdl"}:
        return str(source) if source.exists() else path

    folder_name = publication_folder(title, post_id)
    folder = source.parent if source.parent.name == folder_name else source.parent / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / publication_filename(title, post_id, source.suffix)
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
        try:
            payload = json.loads(old_metadata.read_text(encoding="utf-8"))
            payload["filename"] = target.name
            payload["path"] = str(target)
            new_metadata.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            old_metadata.unlink()
        except (OSError, ValueError, TypeError):
            # No se pierde el archivo multimedia si el JSON está dañado.
            pass
    elif new_metadata.exists():
        try:
            payload = json.loads(new_metadata.read_text(encoding="utf-8"))
            payload["filename"] = target.name
            payload["path"] = str(target)
            new_metadata.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except (OSError, ValueError, TypeError):
            pass
    return str(target)
