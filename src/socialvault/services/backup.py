from pathlib import Path
from datetime import datetime, timedelta
import time


def create_backup(database, directory="backups"):
    Path(directory).mkdir(parents=True, exist_ok=True)
    target = Path(directory) / f"socialvault-{datetime.now().strftime('%Y%m%d-%H%M%S')}.sqlite3"
    database.backup(target)
    return target


def prune_backups(directory="backups", retention_days=14):
    """Remove expired SocialVault database backups while always retaining the newest."""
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
                removed.append(path)
        except OSError:
            continue
    return removed
