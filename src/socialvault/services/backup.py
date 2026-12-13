from pathlib import Path

def create_backup(database, directory="backups"):
    Path(directory).mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    target = Path(directory) / f"socialvault-{datetime.now().strftime('%Y%m%d-%H%M%S')}.sqlite3"
    database.backup(target)
    return target
