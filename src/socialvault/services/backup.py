from pathlib import Path
from datetime import datetime
import json
import os
import shutil
import sqlite3
import time
import tempfile
import zipfile


def create_backup(database, directory="backups", config_dir="config"):
    """Back up SQLite and non-secret configuration; .env/cookies are never copied."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = folder / f"socialvault-{stamp}.sqlite3"
    database.backup(target)

    config_archive = folder / f"socialvault-{stamp}.config.zip"
    config_root = Path(config_dir)
    with zipfile.ZipFile(config_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative in ("settings.json", "channels.txt"):
            source = config_root / relative
            if source.is_file():
                archive.write(source, arcname=relative)
    return target


def prune_backups(directory="backups", retention_days=14):
    """Remove expired backup pairs while always retaining the newest database."""
    folder = Path(directory)
    if not folder.is_dir():
        return []
    backups = sorted(folder.glob("socialvault-*.sqlite3"), key=lambda item: item.stat().st_mtime, reverse=True)
    if len(backups) <= 1:
        return []
    cutoff = time.time() - max(1, int(retention_days)) * 86400
    removed = []
    for path in backups[1:]:
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                path.with_suffix(".config.zip").unlink(missing_ok=True)
                removed.append(path)
        except OSError:
            continue
    return removed


def _check_sqlite(path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"La copia SQLite no existe o está vacía: {path}")
    uri = path.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        result = connection.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        raise ValueError(f"La copia SQLite no superó integrity_check: {result}")


def restore_backup(
    database_path: str | Path,
    backup_path: str | Path,
    config_archive: str | Path | None = None,
    config_dir: str | Path = "config",
) -> Path | None:
    """Restore a verified SQLite backup and optional non-secret config archive.

    A timestamped copy of the current database/config is retained for rollback.
    The caller must stop SocialVault before invoking this function.
    """
    target = Path(database_path).expanduser().resolve()
    source = Path(backup_path).expanduser().resolve()
    config_root = Path(config_dir).expanduser().resolve()
    if source == target:
        raise ValueError("La copia de seguridad no puede ser el propio archivo de destino.")
    _check_sqlite(source)
    target.parent.mkdir(parents=True, exist_ok=True)

    config_data = {}
    if config_archive:
        archive_path = Path(config_archive).expanduser().resolve()
        with zipfile.ZipFile(archive_path, "r") as archive:
            if archive.testzip() is not None:
                raise ValueError("El ZIP de configuración está dañado.")
            names = archive.namelist()
            allowed = {"settings.json", "channels.txt"}
            if any(name not in allowed for name in names) or len(names) != len(set(names)):
                raise ValueError("El ZIP contiene rutas o archivos no permitidos.")
            config_data = {name: archive.read(name) for name in names}
        if "settings.json" in config_data:
            parsed = json.loads(config_data["settings.json"].decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("settings.json en la copia no contiene un objeto JSON.")

    # Checkpoint any cleanly stopped WAL before copying the current database.
    if target.is_file():
        with sqlite3.connect(target) as connection:
            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint and checkpoint[0] != 0:
                raise RuntimeError("La base de datos sigue ocupada; no se puede restaurar con seguridad.")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    safety_database = target.with_name(f"{target.stem}.pre-restore-{stamp}{target.suffix}")
    had_database = target.is_file()
    if had_database:
        shutil.copy2(target, safety_database)

    config_root.mkdir(parents=True, exist_ok=True)
    safety_config = target.parent / f"socialvault-config-pre-restore-{stamp}.zip"
    previous_config = {}
    for name in ("settings.json", "channels.txt"):
        current = config_root / name
        previous_config[name] = current.read_bytes() if current.is_file() else None
    if any(value is not None for value in previous_config.values()):
        with zipfile.ZipFile(safety_config, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, value in previous_config.items():
                if value is not None:
                    archive.writestr(name, value)

    staged_database = target.with_name(f".{target.name}.restore-{stamp}.tmp")
    staged_configs = {}
    try:
        shutil.copy2(source, staged_database)
        _check_sqlite(staged_database)
        for name, data in config_data.items():
            staged = config_root / f".{name}.restore-{stamp}.tmp"
            staged.write_bytes(data)
            staged_configs[name] = staged

        os.replace(staged_database, target)
        for name, staged in staged_configs.items():
            os.replace(staged, config_root / name)
        return safety_database if had_database else None
    except Exception:
        if had_database and safety_database.is_file():
            shutil.copy2(safety_database, target)
        elif not had_database:
            target.unlink(missing_ok=True)
        for name, old_data in previous_config.items():
            current = config_root / name
            if old_data is None:
                current.unlink(missing_ok=True)
            else:
                rollback = config_root / f".{name}.rollback-{stamp}.tmp"
                rollback.write_bytes(old_data)
                os.replace(rollback, current)
        raise
    finally:
        staged_database.unlink(missing_ok=True)
        for staged in staged_configs.values():
            staged.unlink(missing_ok=True)
