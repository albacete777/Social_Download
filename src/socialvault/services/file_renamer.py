import json
from pathlib import Path

from ..utils.validators import safe_filename


def publication_filename(title: str | None, post_id: str, suffix: str) -> str:
    clean_title = safe_filename(title or post_id, max_length=150)
    clean_id = safe_filename(post_id, max_length=50)
    return f"{clean_title} [{clean_id}]{suffix}"


def rename_download(path: str | Path | None, title: str | None, post_id: str) -> str | None:
    """Renombra un archivo ya descargado sin cambiar su contenido ni extensión."""
    if not path:
        return path
    source = Path(path)
    if not source.is_file() or source.suffix.lower() in {".json", ".part", ".ytdl"}:
        return str(source) if source.exists() else path

    target = source.with_name(publication_filename(title, post_id, source.suffix))
    if source == target:
        return str(source)
    if target.exists():
        # Si el destino ya existe, se conserva y se evita sobrescribir datos.
        if target.stat().st_size > 0:
            source.unlink()
            return str(target)
        target.unlink()
    source.rename(target)

    old_metadata = source.with_suffix(".json")
    new_metadata = target.with_suffix(".json")
    if old_metadata.exists() and old_metadata != new_metadata:
        try:
            payload = json.loads(old_metadata.read_text(encoding="utf-8"))
            payload["filename"] = target.name
            new_metadata.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            old_metadata.unlink()
        except (OSError, ValueError, TypeError):
            # El vídeo ya quedó renombrado; un JSON dañado no debe revertirlo.
            pass
    return str(target)
