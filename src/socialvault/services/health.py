from __future__ import annotations

import os
import shutil
from pathlib import Path

from sqlalchemy import text

from .storage_guard import StorageGuard


def collect_health(settings: dict, session=None) -> list[dict]:
    checks = []
    root = Path(settings.get("download_dir", "downloads")).expanduser()
    mountpoint = settings.get("download_mountpoint")
    require_mount = bool(settings.get("require_download_mount"))
    mount_ok = not require_mount or bool(mountpoint and os.path.ismount(mountpoint))
    checks.append({
        "name": "Disco de descargas",
        "ok": mount_ok,
        "detail": str(mountpoint or root) if mount_ok else f"No está montado: {mountpoint or 'sin configurar'}",
    })

    if mount_ok:
        try:
            root.mkdir(parents=True, exist_ok=True)
            probe = root / ".socialvault-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            checks.append({"name": "Permisos de biblioteca", "ok": True, "detail": str(root)})
        except OSError as exc:
            checks.append({"name": "Permisos de biblioteca", "ok": False, "detail": str(exc)})
    else:
        checks.append({"name": "Permisos de biblioteca", "ok": False, "detail": "Se omite la escritura porque el disco no está montado."})

    storage = StorageGuard(settings).check(root, force=True)
    checks.append({
        "name": "Almacenamiento",
        "ok": storage.allowed,
        "detail": storage.reason or (
            f"{storage.used_bytes / 1024**3:.2f} GB usados; "
            f"{storage.free_bytes / 1024**3:.2f} GB libres"
        ),
    })

    ffmpeg_config = settings.get("ffmpeg_location")
    ffmpeg_path = shutil.which(str(ffmpeg_config)) if ffmpeg_config else shutil.which("ffmpeg")
    checks.append({
        "name": "FFmpeg",
        "ok": bool(ffmpeg_path),
        "detail": str(ffmpeg_path or "No encontrado; necesario para combinar ciertos formatos y generar miniaturas de vídeo."),
    })

    try:
        import yt_dlp
        version_module = getattr(yt_dlp, "version", None)
        version = getattr(version_module, "__version__", "instalado")
        checks.append({"name": "yt-dlp", "ok": True, "detail": str(version)})
    except Exception as exc:
        checks.append({"name": "yt-dlp", "ok": False, "detail": str(exc)})

    if session is not None:
        try:
            session.execute(text("SELECT 1"))
            checks.append({"name": "Base de datos", "ok": True, "detail": "SQLite responde correctamente."})
        except Exception as exc:
            checks.append({"name": "Base de datos", "ok": False, "detail": str(exc)})

    if settings.get("discord_control_bot_enabled"):
        token_ok = bool(os.getenv("DISCORD_BOT_TOKEN"))
        checks.append({
            "name": "Bot Discord",
            "ok": token_ok,
            "detail": "Token disponible." if token_ok else "Falta DISCORD_BOT_TOKEN en .env.",
        })

    if settings.get("web_enabled", True):
        remote = settings.get("web_host", "127.0.0.1") not in {"127.0.0.1", "localhost", "::1"}
        token_ok = bool(os.getenv("SOCIALVAULT_WEB_TOKEN"))
        checks.append({
            "name": "Biblioteca web",
            "ok": not remote or token_ok,
            "detail": "Configuración válida." if not remote or token_ok else "Acceso remoto sin token; el servidor no se iniciará.",
        })

    return checks
