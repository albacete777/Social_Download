from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Any

DEFAULTS = {
    "monitor_interval_seconds": 300,
    "minimum_channel_check_interval_seconds": 900,
    "download_dir": "downloads",
    "require_download_mount": False,
    "download_mountpoint": None,
    "minimum_free_space_gb": 1.0,
    "backup_interval_hours": 24,
    "backup_retention_days": 14,
    "web_enabled": True,
    "web_host": "127.0.0.1",
    "web_port": 8765,
    "quality": "best",
    "preferred_format": "mp4",
    "max_concurrent_downloads": 1,
    "download_pause_seconds": 2,
    "download_pause_min_seconds": 15,
    "download_pause_max_seconds": 45,
    "rate_limit_backoff_seconds": [300, 900, 1800, 7200],
    "download_retry_backoff_seconds": [300, 900, 1800, 2700, 3600, 4500, 5400, 6300, 7200],
    "download_retry_max_attempts": 0,
    "max_retries": 0,
    "download_profile_pictures": False,
    "discord_enabled": False,
    "discord_webhook_mode": "single",
    "discord_control_bot_enabled": False,
    "discord_admin_user_ids": [],
    "discord_role_permissions": {
        "queue_control": [],
        "system_control": [],
        "view": [],
    },
    "log_level": "INFO",
    "youtube_cookies_file": None,
    "instagram_cookies_file": None,
    "ytdlp_auto_update_check": True,
    "ytdlp_update_check_interval_seconds": 21600,
    "discord_update_bot_enabled": False,
    "discord_update_channel_id": None,
    "ytdlp_update_hour": 3,
    "storage_limit_gb": None,
    "storage_warning_percent": 85,
    "ffmpeg_location": None,
    "ytdlp_options": {},
}


class ConfigError(ValueError):
    pass


def load_settings(path: str | Path = "config/settings.json") -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"No se pudo leer {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("settings.json debe contener un objeto JSON.")
    result = DEFAULTS | data
    if type(result["monitor_interval_seconds"]) is not int or result["monitor_interval_seconds"] < 30:
        raise ConfigError("monitor_interval_seconds debe ser un entero >= 30.")
    if type(result["minimum_channel_check_interval_seconds"]) is not int or result["minimum_channel_check_interval_seconds"] < 30:
        raise ConfigError("minimum_channel_check_interval_seconds debe ser un entero >= 30.")
    if not isinstance(result["quality"], str) or result["quality"] not in {"best", "1080p", "720p", "original"}:
        raise ConfigError("quality debe ser best, 1080p, 720p u original.")
    if type(result["max_concurrent_downloads"]) is not int or result["max_concurrent_downloads"] < 1:
        raise ConfigError("max_concurrent_downloads debe ser >= 1.")
    if not isinstance(result["download_dir"], str) or not result["download_dir"].strip():
        raise ConfigError("download_dir debe ser una ruta no vacía.")
    if not isinstance(result["require_download_mount"], bool):
        raise ConfigError("require_download_mount debe ser booleano.")
    if result["download_mountpoint"] is not None and not isinstance(result["download_mountpoint"], str):
        raise ConfigError("download_mountpoint debe ser una ruta o null.")
    if (
        type(result["minimum_free_space_gb"]) not in {int, float}
        or not math.isfinite(result["minimum_free_space_gb"])
        or result["minimum_free_space_gb"] < 0
    ):
        raise ConfigError("minimum_free_space_gb debe ser un número finito >= 0.")
    if result["storage_limit_gb"] is not None and (
        type(result["storage_limit_gb"]) not in {int, float}
        or not math.isfinite(result["storage_limit_gb"])
        or result["storage_limit_gb"] <= 0
    ):
        raise ConfigError("storage_limit_gb debe ser un número finito positivo o null.")
    if type(result["storage_warning_percent"]) is not int or not 1 <= result["storage_warning_percent"] <= 100:
        raise ConfigError("storage_warning_percent debe estar entre 1 y 100.")
    if type(result["backup_interval_hours"]) is not int or result["backup_interval_hours"] < 1:
        raise ConfigError("backup_interval_hours debe ser >= 1.")
    if type(result["backup_retention_days"]) is not int or result["backup_retention_days"] < 1:
        raise ConfigError("backup_retention_days debe ser >= 1.")
    if not isinstance(result["web_enabled"], bool):
        raise ConfigError("web_enabled debe ser booleano.")
    if not isinstance(result["web_host"], str) or not result["web_host"].strip():
        raise ConfigError("web_host debe ser una dirección no vacía.")
    if type(result["web_port"]) is not int or not 1 <= result["web_port"] <= 65535:
        raise ConfigError("web_port debe estar entre 1 y 65535.")
    if not isinstance(result["ytdlp_options"], dict):
        raise ConfigError("ytdlp_options debe ser un objeto.")
    if not isinstance(result["discord_admin_user_ids"], list) or any(
        not str(user).isdigit() for user in result["discord_admin_user_ids"]
    ):
        raise ConfigError("discord_admin_user_ids debe ser una lista de IDs numéricos.")
    if not isinstance(result["discord_role_permissions"], dict):
        raise ConfigError("discord_role_permissions debe ser un objeto.")
    for permission in ("queue_control", "system_control", "view"):
        roles = result["discord_role_permissions"].get(permission, [])
        if not isinstance(roles, list) or any(not str(role).isdigit() for role in roles):
            raise ConfigError(f"Los roles de Discord para {permission} deben ser IDs numéricos.")
    if not isinstance(result["discord_webhook_mode"], str) or result["discord_webhook_mode"] not in {"single", "separate"}:
        raise ConfigError("discord_webhook_mode debe ser single o separate.")
    if not isinstance(result["download_retry_backoff_seconds"], list) or not result["download_retry_backoff_seconds"] or any(
        type(x) is not int or x < 1 for x in result["download_retry_backoff_seconds"]
    ):
        raise ConfigError("download_retry_backoff_seconds debe ser una lista de enteros positivos.")
    if type(result["download_retry_max_attempts"]) is not int or result["download_retry_max_attempts"] < 0:
        raise ConfigError("download_retry_max_attempts debe ser un entero >= 0 (0 = ilimitado).")
    if not isinstance(result["rate_limit_backoff_seconds"], list) or not result["rate_limit_backoff_seconds"] or any(
        type(x) is not int or x < 1 for x in result["rate_limit_backoff_seconds"]
    ):
        raise ConfigError("rate_limit_backoff_seconds debe ser una lista de enteros positivos.")
    if type(result["download_pause_seconds"]) is not int or result["download_pause_seconds"] < 0:
        raise ConfigError("download_pause_seconds debe ser un entero >= 0.")
    if (
        type(result["download_pause_min_seconds"]) is not int
        or type(result["download_pause_max_seconds"]) is not int
        or result["download_pause_min_seconds"] < 0
        or result["download_pause_max_seconds"] < result["download_pause_min_seconds"]
    ):
        raise ConfigError("download_pause_min_seconds y download_pause_max_seconds deben ser enteros y formar un intervalo válido.")
    if type(result["max_retries"]) is not int or result["max_retries"] < 0:
        raise ConfigError("max_retries debe ser un entero >= 0.")
    if type(result["ytdlp_update_hour"]) is not int or result["ytdlp_update_hour"] not in {3, 4}:
        raise ConfigError("ytdlp_update_hour debe ser 3 o 4.")
    if type(result["ytdlp_update_check_interval_seconds"]) is not int or result["ytdlp_update_check_interval_seconds"] < 3600:
        raise ConfigError("ytdlp_update_check_interval_seconds debe ser >= 3600.")
    for key in ("discord_enabled", "discord_control_bot_enabled", "discord_update_bot_enabled", "ytdlp_auto_update_check"):
        if not isinstance(result[key], bool):
            raise ConfigError(f"{key} debe ser booleano.")
    return result
