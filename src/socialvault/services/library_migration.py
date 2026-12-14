"""Migración segura de publicaciones dentro de la raíz de descargas configurada."""
import json
import logging
import shutil
from pathlib import Path

from sqlalchemy import select

from ..database.models import Download, Post, Channel
from .file_manager import download_directory
from .file_renamer import MEDIA_EXCLUDED, rename_download
from ..utils.validators import safe_filename


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _move_folder_contents(source: Path, destination: Path) -> None:
    """Mueve sin sobrescribir: ante colisiones conserva ambos archivos."""
    destination.mkdir(parents=True, exist_ok=True)
    for item in list(source.iterdir()):
        target = destination / item.name
        if item.is_dir():
            if not target.exists():
                shutil.move(str(item), str(target))
            else:
                _move_folder_contents(item, target)
                try:
                    item.rmdir()
                except OSError:
                    pass
        elif item.is_file():
            if target.exists():
                stem, suffix = target.stem, target.suffix
                number = 2
                while (destination / f"{stem} ({number}){suffix}").exists():
                    number += 1
                target = destination / f"{stem} ({number}){suffix}"
            shutil.move(str(item), str(target))
    try:
        source.rmdir()
    except OSError:
        pass


def migrate_download_library(session, configured_root: str | Path, logger=None) -> dict:
    """
    Reorganiza únicamente medios reconocibles dentro de download_dir.
    No borra archivos: mueve carpetas y conserva colisiones con otro nombre.
    """
    log = logger or logging.getLogger("socialvault.migration")
    root = Path(configured_root).expanduser()
    # No crear el punto de montaje si el disco configurado no está disponible.
    if not root.is_dir():
        log.warning("Se omite la migración: la carpeta de descargas no está montada o no existe: %s", root)
        return {"moved": 0, "recovered": 0, "skipped": 0}
    root = root.resolve()

    # Índice de medios por ID para recuperar archivos aunque SQLite conserve
    # una ruta antigua o el nombre del archivo no coincida con el título.
    by_id = {}
    try:
        for item in root.rglob("*"):
            if not item.is_file() or item.suffix.lower() in MEDIA_EXCLUDED:
                continue
            candidates = set()
            for part in (item.name, item.parent.name):
                if "[" in part and part.endswith("]"):
                    candidates.add(part.rsplit("[", 1)[-1][:-1])
            for candidate in candidates:
                if candidate:
                    by_id.setdefault(candidate, []).append(item)
            # Algunos medios tienen nombres aleatorios; su sidecar JSON puede
            # identificar la publicación de forma inequívoca.
            sidecar = item.with_suffix(".json")
            if sidecar.is_file():
                try:
                    post_id = str(json.loads(sidecar.read_text(encoding="utf-8")).get("id") or "")
                    if post_id:
                        by_id.setdefault(post_id, []).append(item)
                except (OSError, ValueError, TypeError):
                    pass
    except OSError:
        log.exception("No se pudo recorrer la carpeta configurada: %s", root)
        return {"moved": 0, "recovered": 0, "skipped": 0}

    moved = recovered = skipped = 0
    records = list(session.scalars(select(Download).where(Download.path.is_not(None))))
    for record in records:
        post = session.get(Post, record.post_id)
        if post is None:
            skipped += 1
            continue
        channel = session.get(Channel, post.channel_id)
        if channel is None:
            skipped += 1
            continue
        creator = channel.creator
        post_id = safe_filename(post.original_id, max_length=50)
        source = Path(record.path).expanduser()
        candidate = source if source.is_file() and _inside(source, root) else None
        if candidate is None:
            matches = by_id.get(post_id) or by_id.get(str(post.original_id)) or []
            candidate = next((p for p in matches if p.is_file() and _inside(p, root)), None)
        recovered_from_library = candidate is not None and candidate != source
        if candidate is None:
            skipped += 1
            continue

        try:
            old_path = candidate
            # Primero normaliza la carpeta de publicación en su ubicación actual.
            normalized = Path(rename_download(candidate, post.title, post.original_id))
            if not normalized.is_file():
                skipped += 1
                continue
            content_type = "shorts" if post.platform == "youtube" and "/shorts/" in str(post.url or "") else "videos"
            destination = download_directory(root, creator.name, post.platform, content_type=content_type)
            target_folder = destination / normalized.parent.name
            if normalized.parent.resolve() != destination.resolve():
                if normalized.parent.resolve() != target_folder.resolve():
                    _move_folder_contents(normalized.parent, target_folder)
                normalized = target_folder / normalized.name
            if not normalized.is_file():
                skipped += 1
                continue

            # Corrige también la ruta escrita dentro del JSON lateral, si existe.
            sidecar = normalized.with_suffix(".json")
            if sidecar.is_file():
                try:
                    data = json.loads(sidecar.read_text(encoding="utf-8"))
                    data["path"] = str(normalized)
                    data["filename"] = normalized.name
                    sidecar.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                except (OSError, ValueError, TypeError):
                    pass

            record.path = str(normalized)
            if str(old_path) != str(normalized):
                moved += 1
            if recovered_from_library:
                recovered += 1
        except (OSError, ValueError, shutil.Error):
            log.exception("No se pudo migrar la publicación %s (%s).", post.original_id, old_path)
            skipped += 1

    session.commit()
    log.info(
        "Migración de biblioteca en %s: %s rutas movidas/normalizadas, %s recuperadas, %s omitidas.",
        root, moved, recovered, skipped,
    )
    return {"moved": moved, "recovered": recovered, "skipped": skipped}
