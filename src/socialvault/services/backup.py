from pathlib import Path
from datetime import datetime
import shutil
import time
import zipfile


def create_backup(database, directory="backups", config_dir="config"):
    """Back up SQLite and non-secret configuration; .env/cookies are never copied."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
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
