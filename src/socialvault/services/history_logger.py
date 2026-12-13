from datetime import datetime
from pathlib import Path
from threading import RLock
import logging

_LOCKS: dict[str, RLock] = {}

class HistoryLogger:
    def __init__(self, creator_dir: str | Path):
        self.directory = Path(creator_dir)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "historial.txt"
        self._lock = _LOCKS.setdefault(str(self.path.resolve()), RLock())

    def log(self, category: str, message: str, details: str | None = None):
        allowed = {"INFO","MONITOR","DETECTION","DOWNLOAD","SUCCESS","ERROR","PROFILE","CONFIG","MAINTENANCE","BACKUP"}
        if category not in allowed:
            raise ValueError(f"Categoría no permitida: {category}")
        timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
        block = f"[{timestamp}] [{category}]\\n{message}\\n"
        if details:
            block += f"{details}\\n"
        with self._lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(block + "\\n")
                f.flush()
