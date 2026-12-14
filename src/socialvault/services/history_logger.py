from datetime import datetime
from pathlib import Path
from threading import RLock
import logging

from ..database.models import AuditLog

_LOCKS: dict[str, RLock] = {}


class HistoryLogger:
    def __init__(self, creator_dir: str | Path, session_factory=None, actor_name: str | None = None):
        self.directory = Path(creator_dir)
        self.path = self.directory / "historial.txt"
        self._lock = _LOCKS.setdefault(str(self.path.resolve()), RLock())
        self.session_factory = session_factory
        self.actor_name = actor_name or self.directory.name
        self.logger = logging.getLogger("socialvault.history")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.logger.exception("No se pudo crear el directorio de historial: %s", self.directory)
            self.path = None

    def log(self, category: str, message: str, details: str | None = None):
        allowed = {"INFO", "MONITOR", "DETECTION", "DOWNLOAD", "SUCCESS", "ERROR", "PROFILE", "CONFIG", "MAINTENANCE", "BACKUP"}
        if category not in allowed:
            raise ValueError(f"Categoría no permitida: {category}")
        timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
        block = f"[{timestamp}] [{category}]\n{message}\n"
        if details:
            block += f"{details}\n"
        if self.path is not None:
            try:
                with self._lock:
                    with self.path.open("a", encoding="utf-8") as file:
                        file.write(block + "\n")
                        file.flush()
            except OSError:
                self.logger.exception("No se pudo escribir el historial local: %s", self.path)

        if self.session_factory:
            try:
                with self.session_factory() as session:
                    session.add(AuditLog(
                        actor_id="system",
                        actor_name=self.actor_name[:160],
                        action=f"history:{category.lower()}"[:100],
                        result=category[:40],
                        details=(message + (f"\n{details}" if details else ""))[:2000],
                    ))
                    session.commit()
            except Exception:
                self.logger.exception("No se pudo guardar el evento %s en el historial global.", category)
