from pathlib import Path
import json
import os
import platform
import subprocess
import sys
import tempfile
import venv

from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.panel import Panel

console = Console()
ROOT = Path(__file__).resolve().parent


def run(command):
    console.print(f"[cyan]$ {' '.join(map(str, command))}[/cyan]")
    subprocess.check_call(command, cwd=ROOT)


def save_settings(settings):
    path = ROOT / "config/settings.json"
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def choose_download_directory(settings):
    """Select the library and record the real external mountpoint, even if it is unplugged."""
    current = settings.get("download_dir", "downloads")
    while True:
        raw_path = Prompt.ask(
            "¿Dónde quieres guardar los vídeos descargados?",
            default=str(current),
        ).strip()
        if not raw_path:
            console.print("[yellow]Indica una ruta válida.[/yellow]")
            continue

        destination = Path(raw_path).expanduser()
        if not destination.is_absolute():
            destination = ROOT / destination
        destination = destination.resolve()

        external_prefix = next(
            (
                Path(prefix) for prefix in ("/media", "/mnt", "/run/media")
                if destination == Path(prefix) or Path(prefix) in destination.parents
            ),
            None,
        )
        mountpoint = None
        if external_prefix:
            for candidate in (destination, *destination.parents):
                if candidate == external_prefix.parent:
                    break
                if os.path.ismount(candidate):
                    mountpoint = candidate.resolve()
                    break

            if mountpoint is None:
                parts = destination.parts
                if str(external_prefix) == "/media" and len(parts) >= 4:
                    guessed = Path(*parts[:4])
                elif str(external_prefix) == "/mnt" and len(parts) >= 3:
                    guessed = Path(*parts[:3])
                elif str(external_prefix) == "/run/media" and len(parts) >= 5:
                    guessed = Path(*parts[:5])
                else:
                    guessed = destination.parent

                while True:
                    raw_mount = Prompt.ask(
                        "El disco no está montado. Indica su punto de montaje esperado",
                        default=str(guessed),
                    ).strip()
                    mountpoint = Path(raw_mount).expanduser().resolve()
                    if mountpoint in {Path("/"), external_prefix}:
                        console.print("[yellow]Indica el punto de montaje del volumen, no el directorio base del sistema.[/yellow]")
                        continue
                    try:
                        destination.relative_to(mountpoint)
                    except ValueError:
                        console.print("[yellow]La carpeta de descargas debe estar dentro del punto de montaje indicado.[/yellow]")
                        continue
                    break

                if not os.path.ismount(mountpoint):
                    console.print(
                        f"[yellow]El disco no está montado en {mountpoint}. "
                        "No crearé carpetas ni escribiré en la tarjeta SD.[/yellow]"
                    )
                    if not Confirm.ask("¿Guardar esta ruta para cuando conectes el disco?", default=True):
                        continue

        if not external_prefix or (mountpoint and os.path.ismount(mountpoint)):
            try:
                destination.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(prefix=".socialvault-write-test-", dir=destination, delete=True):
                    pass
            except OSError as exc:
                console.print(f"[red]No se puede escribir en esa carpeta: {exc}[/red]")
                if not Confirm.ask("¿Quieres probar otra ubicación?", default=True):
                    raise SystemExit("Instalación cancelada: carpeta de vídeos no válida.")
                continue

        settings["download_dir"] = str(destination)
        settings["require_download_mount"] = bool(external_prefix)
        settings["download_mountpoint"] = str(mountpoint) if external_prefix else None
        console.print(f"[green]Los vídeos se guardarán en: {destination}[/green]")
        if mountpoint:
            console.print(f"[green]Disco externo requerido: {mountpoint}[/green]")
        return


def _save_env(values):
    envfile = ROOT / ".env"
    existing = {}
    if envfile.exists():
        for line in envfile.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                existing[key.strip()] = value.strip()
    existing.update(values)
    envfile.write_text("".join(f"{key}={value}\n" for key, value in existing.items()), encoding="utf-8")
    if os.name == "posix":
        os.chmod(envfile, 0o600)


def configure_discord(settings):
    if not Confirm.ask("¿Configurar notificaciones Discord?", default=bool(settings.get("discord_enabled"))):
        settings["discord_enabled"] = False
        settings["discord_update_bot_enabled"] = False
        return
    mode = Prompt.ask("¿Un webhook único o tres webhooks separados?", choices=["single", "separate"], default=settings.get("discord_webhook_mode", "single"))
    settings["discord_webhook_mode"] = mode
    if mode == "single":
        hook = Prompt.ask("Webhook de Discord", password=True).strip()
        if not hook.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/")):
            console.print("[yellow]Webhook no válido; Discord queda desactivado.[/yellow]")
            settings["discord_enabled"] = False
            return
        _save_env({"DISCORD_WEBHOOK_URL": hook, "DISCORD_DOWNLOADS_WEBHOOK_URL": "", "DISCORD_UPDATES_WEBHOOK_URL": "", "DISCORD_ALERTS_WEBHOOK_URL": ""})
    else:
        values = {}
        for key, label in (("DISCORD_DOWNLOADS_WEBHOOK_URL", "descargas"), ("DISCORD_UPDATES_WEBHOOK_URL", "actualizaciones"), ("DISCORD_ALERTS_WEBHOOK_URL", "errores y advertencias")):
            hook = Prompt.ask(f"Webhook para {label}", password=True).strip()
            if not hook.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/")):
                console.print(f"[yellow]Webhook de {label} no válido; se cancela la configuración separada.[/yellow]")
                settings["discord_enabled"] = False
                return
            values[key] = hook
        _save_env(values)
    settings["discord_enabled"] = True
    if Confirm.ask("¿Configurar avisos automáticos de actualización de yt-dlp por Discord?", default=False):
        token = Prompt.ask("Token del bot (se guardará en .env)", password=True).strip()
        channel = Prompt.ask("ID del canal de Discord donde publicará avisos").strip()
        if token and channel.isdigit():
            _save_env({"DISCORD_BOT_TOKEN": token})
            settings["discord_update_bot_enabled"] = True
            settings["discord_update_channel_id"] = int(channel)
            hour = Prompt.ask("¿A qué hora debe actualizarse yt-dlp?", choices=["03:00", "04:00"], default="03:00")
            settings["ytdlp_update_hour"] = int(hour.split(":")[0])
        else:
            settings["discord_update_bot_enabled"] = False
            console.print("[yellow]Token o ID inválido; los avisos automáticos quedan desactivados.[/yellow]")


def configure_control_bot(settings):
    """Configure slash commands separately from optional webhook notifications."""
    if not Confirm.ask("¿Activar el bot de control de SocialVault en Discord?", default=bool(settings.get("discord_control_bot_enabled"))):
        settings["discord_control_bot_enabled"] = False
        return

    existing_token = ""
    envfile = ROOT / ".env"
    if envfile.is_file():
        for line in envfile.read_text(encoding="utf-8").splitlines():
            if line.startswith("DISCORD_BOT_TOKEN="):
                existing_token = line.split("=", 1)[1].strip()
                break
    token = existing_token or Prompt.ask("Token del bot de Discord", password=True).strip()
    if not token:
        settings["discord_control_bot_enabled"] = False
        console.print("[yellow]No se indicó token; el bot de control queda desactivado.[/yellow]")
        return

    admin_id = Prompt.ask("Tu ID de usuario de Discord (administrador)").strip()
    if not admin_id.isdigit():
        settings["discord_control_bot_enabled"] = False
        console.print("[yellow]ID no válido; el bot de control queda desactivado.[/yellow]")
        return

    _save_env({"DISCORD_BOT_TOKEN": token})
    settings["discord_control_bot_enabled"] = True
    settings["discord_admin_user_ids"] = [admin_id]
    permissions = {}
    for key, label in (
        ("queue_control", "controlar la cola"),
        ("system_control", "parar, reiniciar y actualizar"),
        ("view", "consultar estado, cola y errores"),
    ):
        raw = Prompt.ask(
            f"IDs de roles autorizados para {label} (separados por comas; vacío = solo tú)",
            default="",
        ).strip()
        permissions[key] = [item.strip() for item in raw.split(",") if item.strip().isdigit()]
    settings["discord_role_permissions"] = permissions
    console.print("[green]Bot de control configurado. El token se guarda únicamente en .env.[/green]")


def configure_web_library(settings):
    """Configure the embedded browser library and protect non-local binding."""
    settings["web_enabled"] = Confirm.ask("¿Activar la biblioteca web de SocialVault?", default=True)
    if not settings["web_enabled"]:
        return
    settings["web_port"] = int(Prompt.ask("Puerto de la biblioteca web", default=str(settings.get("web_port", 8765))))
    access = Prompt.ask(
        "Acceso web",
        choices=["local", "network"],
        default="local",
    )
    if access == "local":
        settings["web_host"] = "127.0.0.1"
        _save_env({"SOCIALVAULT_WEB_TOKEN": ""})
        console.print("[green]La web solo será accesible desde la propia Raspberry Pi.[/green]")
    else:
        settings["web_host"] = "0.0.0.0"
        token = Prompt.ask("Contraseña/token de acceso remoto", password=True).strip()
        if len(token) < 16:
            settings["web_host"] = "127.0.0.1"
            console.print("[yellow]Token demasiado corto. Se mantiene el acceso local.[/yellow]")
        else:
            _save_env({"SOCIALVAULT_WEB_TOKEN": token})
            console.print("[yellow]El acceso remoto debe utilizar HTTPS o una VPN privada; no expongas el puerto directamente a Internet.[/yellow]")


def configure_advanced_settings(settings):
    if Confirm.ask("¿Usar cookies de tu propia sesión de YouTube? (opcional)", default=False):
        cookie_path = Path(Prompt.ask("Ruta al archivo cookies.txt de Netscape").strip()).expanduser()
        if cookie_path.is_file():
            settings["youtube_cookies_file"] = str(cookie_path.resolve())
            console.print("[green]Archivo de cookies configurado.[/green]")
        else:
            settings["youtube_cookies_file"] = None
            console.print("[yellow]No se encontró el archivo; las cookies quedan desactivadas.[/yellow]")
    else:
        settings["youtube_cookies_file"] = None

    if Confirm.ask("¿Usar cookies de tu propia sesión de Instagram? (opcional)", default=False):
        cookie_path = Path(Prompt.ask("Ruta al archivo cookies.txt de Instagram").strip()).expanduser()
        if cookie_path.is_file():
            settings["instagram_cookies_file"] = str(cookie_path.resolve())
            console.print("[green]Archivo de cookies de Instagram configurado.[/green]")
        else:
            settings["instagram_cookies_file"] = None
            console.print("[yellow]No se encontró el archivo; las cookies de Instagram quedan desactivadas.[/yellow]")
    else:
        settings["instagram_cookies_file"] = None

    settings["ytdlp_auto_update_check"] = bool(settings.get("discord_update_bot_enabled")) and Confirm.ask("¿Detectar versiones nuevas y programar la actualización de madrugada?", default=True)
    settings["download_pause_min_seconds"] = int(Prompt.ask("Pausa mínima entre descargas (segundos)", default=str(settings.get("download_pause_min_seconds", 15))))
    settings["download_pause_max_seconds"] = int(Prompt.ask("Pausa máxima entre descargas (segundos)", default=str(settings.get("download_pause_max_seconds", 45))))
    settings["minimum_channel_check_interval_seconds"] = int(Prompt.ask("Intervalo mínimo entre consultas a cada canal (segundos)", default=str(settings.get("minimum_channel_check_interval_seconds", 900))))
    storage_limit = Prompt.ask(
        "Límite máximo de biblioteca en GB (0 = sin límite)",
        default=str(settings.get("storage_limit_gb") or 0),
    ).strip()
    settings["storage_limit_gb"] = float(storage_limit) if storage_limit and float(storage_limit) > 0 else None
    settings["storage_warning_percent"] = int(Prompt.ask(
        "Porcentaje para avisar antes del límite",
        default=str(settings.get("storage_warning_percent", 85)),
    ))
    settings["minimum_free_space_gb"] = float(Prompt.ask(
        "Espacio libre mínimo que debe quedar en el disco (GB)",
        default=str(settings.get("minimum_free_space_gb", 1.0)),
    ))
    settings["backup_interval_hours"] = int(Prompt.ask(
        "Frecuencia de copias de seguridad (horas)",
        default=str(settings.get("backup_interval_hours", 24)),
    ))
    settings["backup_retention_days"] = int(Prompt.ask(
        "Días que se conservarán las copias de seguridad",
        default=str(settings.get("backup_retention_days", 14)),
    ))
    


def main():
    console.print(Panel("Instalador de SocialVault", style="bold cyan"))
    if sys.version_info < (3, 11):
        console.print("[red]Se requiere Python 3.11 o superior.[/red]")
        raise SystemExit(1)
    if not (ROOT / "requirements.txt").exists():
        raise SystemExit("No se encuentra requirements.txt")

    use_venv = Confirm.ask("¿Quieres utilizar un entorno virtual?", default=True)
    python = sys.executable
    if use_venv:
        env = ROOT / ".venv"
        if env.exists():
            if Confirm.ask("Ya existe .venv. ¿Reutilizarlo?", default=True):
                pass
            elif Confirm.ask("¿Eliminarlo y recrearlo?", default=False):
                import shutil
                shutil.rmtree(env)
            else:
                console.print("Instalación cancelada.")
                return
        if not env.exists():
            venv.EnvBuilder(with_pip=True).create(env)
        python = str(env / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))

    run([python, "-m", "pip", "install", "--upgrade", "pip"])
    run([python, "-m", "pip", "install", "-r", "requirements.txt"])

    for folder in ("config", "creators", "logs", "backups"):
        (ROOT / folder).mkdir(exist_ok=True)

    settings_path = ROOT / "config/settings.json"
    if settings_path.exists():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"No se pudo leer config/settings.json: {exc}") from exc
        if not isinstance(settings, dict):
            raise SystemExit("config/settings.json debe contener un objeto JSON.")
    else:
        settings = {
            "monitor_interval_seconds": 300,
            "quality": "best",
            "download_dir": "downloads",
            "discord_enabled": False,
        }

    choose_download_directory(settings)
    configure_discord(settings)
    configure_control_bot(settings)
    configure_web_library(settings)
    configure_advanced_settings(settings)
    save_settings(settings)

    # Validate the exact persisted configuration before enabling a service;
    # otherwise systemd could repeatedly restart an invalid installation.
    sys.path.insert(0, str(ROOT / "src"))
    from socialvault.config import load_settings
    try:
        settings = load_settings(settings_path)
    except (ValueError, OSError, TypeError) as exc:
        raise SystemExit(f"Configuración no válida; no se habilitará el inicio automático: {exc}") from exc

    console.print("[green]Instalación de dependencias y configuración completadas.[/green]")
    console.print(f"Carpeta de vídeos: {settings['download_dir']}")
    console.print(f"Discord: {'activado' if settings.get('discord_enabled') else 'desactivado'}")

    if Confirm.ask("¿Configurar SocialVault para que se inicie automáticamente y se recupere si se reinicia la Raspberry Pi?", default=True):
        run([python, "scripts/autostart.py"])
        if platform.system() == "Linux":
            console.print(
                "[yellow]Para que también arranque al encender la Raspberry Pi sin iniciar sesión, "
                "ejecuta una vez: sudo loginctl enable-linger \"$USER\"[/yellow]"
            )
    else:
        console.print("[yellow]Inicio automático no configurado. Puedes activarlo después con scripts/autostart.py.[/yellow]")
        console.print(f"Ejecuta manualmente: {python} main.py")


if __name__ == "__main__":
    main()
