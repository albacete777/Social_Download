from __future__ import annotations

import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path


def storage_mount_error(root: str | Path, settings: dict) -> str | None:
    """Return a reason when the configured library is not safely inside its mounted disk."""
    if not settings.get("require_download_mount"):
        return None
    configured = settings.get("download_mountpoint")
    if not configured:
        return "No se ha configurado el punto de montaje del disco de descargas."
    try:
        mountpoint = Path(configured).expanduser().resolve()
        library = Path(root).expanduser().resolve()
        if mountpoint in {Path("/"), Path("/media"), Path("/mnt"), Path("/run/media")}:
            return f"El punto de montaje configurado es demasiado amplio y no es seguro: {mountpoint}"
        if not os.path.ismount(mountpoint):
            return f"El almacenamiento externo no está montado: {mountpoint}"
        try:
            library.relative_to(mountpoint)
        except ValueError:
            return (
                f"La biblioteca configurada ({library}) está fuera del disco montado "
                f"({mountpoint}); se bloquea la escritura por seguridad."
            )
    except OSError as exc:
        return f"No se puede verificar el punto de montaje: {exc}"
    return None


@dataclass(frozen=True)
class StorageCheck:
    allowed: bool
    warning: bool
    reason: str | None
    used_bytes: int
    free_bytes: int
    limit_bytes: int | None


class StorageGuard:
    """Prevent downloads when the configured library or backing disk is full."""

    def __init__(self, settings: dict, cache_seconds: int = 20):
        self.settings = settings
        self.cache_seconds = max(0, cache_seconds)
        self._checked_at = 0.0
        self._cached: StorageCheck | None = None

    def invalidate(self):
        self._checked_at = 0.0
        self._cached = None

    @staticmethod
    def _directory_size(root: Path) -> int:
        total = 0
        if not root.is_dir():
            return 0
        for current, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if not name.startswith(".socialvault-")]
            for name in files:
                path = Path(current) / name
                try:
                    if not path.is_symlink():
                        total += path.stat().st_size
                except OSError:
                    continue
        return total

    def check(self, root: str | Path, force: bool = False) -> StorageCheck:
        now = time.monotonic()
        if not force and self._cached is not None and now - self._checked_at < self.cache_seconds:
            return self._cached

        library = Path(root).expanduser()
        mount_error = storage_mount_error(library, self.settings)
        if mount_error:
            result = StorageCheck(False, True, mount_error, 0, 0, None)
            self._cached, self._checked_at = result, now
            return result

        try:
            library.mkdir(parents=True, exist_ok=True)
            usage = shutil.disk_usage(library)
            used = self._directory_size(library)
        except OSError as exc:
            result = StorageCheck(False, True, f"No se puede acceder a la biblioteca: {exc}", 0, 0, None)
            self._cached, self._checked_at = result, now
            return result

        configured_limit = self.settings.get("storage_limit_gb")
        limit = int(float(configured_limit) * (1024 ** 3)) if configured_limit else None
        warning_percent = int(self.settings.get("storage_warning_percent", 85))
        minimum_free = int(float(self.settings.get("minimum_free_space_gb", 1.0)) * (1024 ** 3))

        reason = None
        warning = False
        if limit is not None and used >= limit:
            reason = (
                f"La biblioteca ha alcanzado el límite configurado "
                f"({used / 1024**3:.2f} / {limit / 1024**3:.2f} GB)."
            )
        elif usage.free < minimum_free:
            reason = (
                f"Queda menos de {minimum_free / 1024**3:.2f} GB libres "
                f"en el disco ({usage.free / 1024**3:.2f} GB)."
            )
        elif limit is not None and used >= limit * warning_percent / 100:
            warning = True

        result = StorageCheck(reason is None, warning, reason, used, usage.free, limit)
        self._cached, self._checked_at = result, now
        return result
