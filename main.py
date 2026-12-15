from pathlib import Path
import argparse, sys, time, signal, random, os, threading, shutil, subprocess
from collections import Counter
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from sqlalchemy import select
from dotenv import load_dotenv
import uvicorn
sys.path.insert(0, str(Path(__file__).parent / "src"))
from socialvault.config import load_settings
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, QueueTask, AuditLog
from socialvault.utils.logger import configure_logging
from socialvault.utils.validators import validate_channel_url
from socialvault.services.file_manager import creator_directory
from socialvault.services.history_logger import HistoryLogger
from socialvault.services.discord import DiscordNotifier
from socialvault.services.discord_update_bot import YtDlpUpdateBot
from socialvault.services.discord_control_bot import DiscordControlBot
from socialvault.services.runtime_state import consume_system_action_details
from socialvault.core.monitor import Monitor
from socialvault.core.download_manager import DownloadManager
from socialvault.core.queue_manager import QueueManager
from socialvault.core.scheduler import Scheduler
from socialvault.services.backup import create_backup, prune_backups
from socialvault.services.health import collect_health
from socialvault.web.app import create_app

console = Console()



def acquire_instance_lock(lock_path=None):
    """Prevent a second SocialVault worker from processing the same queue."""
    inherited_fd = os.environ.pop("SOCIALVAULT_LOCK_FD", None)
    if inherited_fd is not None:
        try:
            return os.fdopen(int(inherited_fd), "a+")
        except (OSError, ValueError):
            pass
    path = Path(lock_path) if lock_path is not None else Path(__file__).resolve().parent / ".socialvault.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            if not handle.read(1):
                handle.seek(0)
                handle.write(" ")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (OSError, BlockingIOError) as exc:
        handle.close()
        raise SystemExit("Ya hay otra instancia de SocialVault en ejecución; no se iniciará un segundo trabajador.") from exc
    handle.seek(0)
    handle.truncate()
    handle.write(f"{os.getpid()}\\n")
    handle.flush()
    return handle


def preserve_instance_lock_for_exec(handle):
    """Keep the same OS lock held when an update replaces this process with execv."""
    if handle is None:
        return
    os.set_inheritable(handle.fileno(), True)
    os.environ["SOCIALVAULT_LOCK_FD"] = str(handle.fileno())


def add_channel(session, creator_name, url):
    platform, url = validate_channel_url(url)
    creator = session.scalar(select(Creator).where(Creator.name == creator_name))
    if not creator:
        creator = Creator(name=creator_name)
        session.add(creator)
        session.flush()
        creator_directory(creator_name)
        HistoryLogger(creator_directory(creator_name)).log("INFO", f"Creador registrado: {creator_name}")
    if session.scalar(select(Channel).where(Channel.platform == platform, Channel.url == url)):
        raise ValueError("Ese canal ya está registrado.")
    channel = Channel(creator_id=creator.id, platform=platform, url=url)
    session.add(channel)
    session.commit()
    HistoryLogger(creator_directory(creator_name)).log("INFO", f"Canal añadido: {url}", f"Plataforma: {platform}")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="SocialVault — monitor y archivo multimedia")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--check-now", action="store_true")
    parser.add_argument("--add-channel", action="store_true")
    parser.add_argument("--list-creators", action="store_true")
    parser.add_argument("--maintenance", action="store_true")
    parser.add_argument("--backup", action="store_true")
    parser.add_argument("--diagnostics", action="store_true")
    parser.add_argument("--download-history", action="store_true")
    args = parser.parse_args()
    instance_lock = None
    if not (args.status or args.list_creators or args.diagnostics):
        instance_lock = acquire_instance_lock()
    settings = load_settings()
    logger = configure_logging(settings["log_level"])
    db = Database()
    db.initialize()
    session = db.Session()
    notifier = DiscordNotifier(settings["discord_enabled"], mode=settings.get("discord_webhook_mode", "single"))
    operation_lock = threading.Lock()

    def audit_system_action(request, result, details=""):
        try:
            with db.Session() as audit_session:
                audit_session.add(AuditLog(
                    actor_id=str(request.get("actor_id") or "system"),
                    actor_name=str(request.get("actor_name") or "system")[:160],
                    action=f"system:{request.get('action', 'unknown')}"[:100],
                    result=result[:40],
                    details=details[:2000] if details else None,
                ))
                audit_session.commit()
        except Exception:
            logger.exception("No se pudo guardar la auditoría de la operación del sistema.")

    def run_monitor(force=False):
        with operation_lock:
            with db.Session() as scan_session:
                Monitor(scan_session, logger, settings, session_factory=db.Session).check_all(force=force)

    if args.add_channel:
        name = console.input("Nombre del creador: ").strip()
        url = console.input("URL del canal: ").strip()
        try:
            add_channel(session, name, url)
            console.print("[green]Canal añadido.[/green]")
        except Exception as exc:
            console.print(f"[red]{exc}[/red]")
        finally:
            session.close()
        return

    if args.list_creators:
        for creator in session.scalars(select(Creator)):
            console.print(f"[bold]{creator.name}[/bold] — {len(creator.channels)} canales")
        session.close()
        return

    if args.check_now:
        run_monitor(force=True)
        session.close()
        return

    if args.diagnostics:
        checks = collect_health(settings, session)
        table = Table(title="SocialVault — diagnóstico")
        table.add_column("Comprobación")
        table.add_column("Estado")
        table.add_column("Detalle")
        for check in checks:
            table.add_row(check["name"], "[green]OK[/green]" if check["ok"] else "[red]ERROR[/red]", check["detail"])
        console.print(table)
        session.close()
        return 0 if all(check["ok"] for check in checks) else 1

    if args.backup:
        console.print(f"Backup creado: {create_backup(db)}")
        session.close()
        return

    if args.status:
        counts = Counter(session.scalars(select(QueueTask.status)))
        labels = {
            "QUEUED": "En cola", "DOWNLOADING": "Descargando", "DONE": "Descargados",
            "RETRY_WAIT": "Reintentando", "FAILED": "Fallidos", "PAUSED": "Pausados",
        }
        table = Table(title="SocialVault — estado operativo de la cola")
        table.add_column("Estado")
        table.add_column("Cantidad", justify="right")
        for key in ("QUEUED", "DOWNLOADING", "DONE", "RETRY_WAIT", "FAILED", "PAUSED"):
            table.add_row(labels[key], str(counts.get(key, 0)))
        console.print(table)
        session.close()
        return

    if args.maintenance:
        console.print("Mantenimiento básico: no se realizan acciones destructivas automáticamente.")
        session.close()
        return

    QueueManager(session).recover()
    if args.download_history:
        console.print("Buscando publicaciones disponibles en los perfiles registrados...")
    run_monitor(force=args.download_history)

    # A single startup scan classifies new YouTube Shorts from extractor metadata.
    # Do not force a second full request to every YouTube channel on each restart.

    console.print(Panel("SocialVault iniciado. Ctrl+C para detener.", title="SocialVault"))

    def scheduled_backup():
        try:
            target = create_backup(db)
            removed = prune_backups(retention_days=settings.get("backup_retention_days", 14))
            logger.info("Copia de seguridad creada: %s (%s copias antiguas retiradas).", target, len(removed))
        except Exception:
            logger.exception("No se pudo crear la copia de seguridad automática.")
            notifier.send("**SocialVault — error de copia de seguridad**\nRevisa los logs del servicio.", category="alerts")

    scheduler = Scheduler(
        run_monitor,
        settings["monitor_interval_seconds"],
        backup_job=scheduled_backup,
        backup_interval_hours=settings.get("backup_interval_hours", 24),
    )
    downloader = DownloadManager(session, settings, logger, notifier, session_factory=db.Session)
    if not list(Path("backups").glob("socialvault-*.sqlite3")):
        scheduled_backup()
    scheduler.start()
    web_server = None
    web_thread = None
    if settings.get("web_enabled", True):
        host = settings.get("web_host", "127.0.0.1")
        web_token = os.getenv("SOCIALVAULT_WEB_TOKEN")
        if host not in {"127.0.0.1", "localhost", "::1"} and not web_token:
            logger.error("La biblioteca web no se inicia en una interfaz remota sin SOCIALVAULT_WEB_TOKEN.")
        else:
            web_server = uvicorn.Server(uvicorn.Config(
                create_app(settings["download_dir"], access_token=web_token if host not in {"127.0.0.1", "localhost", "::1"} else None, require_mount=settings.get("require_download_mount", False), mountpoint=settings.get("download_mountpoint"), session_factory=db.Session),
                host=host,
                port=int(settings.get("web_port", 8765)),
                log_level=settings.get("log_level", "info").lower(),
            ))
            web_thread = threading.Thread(target=web_server.run, name="socialvault-web", daemon=True)
            web_thread.start()
            logger.info("Biblioteca web disponible en http://%s:%s", host, settings.get("web_port", 8765))
    control_bot = None
    if settings.get("discord_control_bot_enabled") and os.getenv("DISCORD_BOT_TOKEN"):
        control_bot = DiscordControlBot(os.getenv("DISCORD_BOT_TOKEN"), db.Session, settings)

    update_bot = None
    if settings.get("ytdlp_auto_update_check", True) and settings.get("discord_update_bot_enabled") and os.getenv("DISCORD_BOT_TOKEN") and settings.get("discord_update_channel_id"):
        update_bot = YtDlpUpdateBot(
            os.getenv("DISCORD_BOT_TOKEN"),
            settings["discord_update_channel_id"],
            settings.get("ytdlp_update_check_interval_seconds", 21600),
            operation_lock=operation_lock,
            update_hour=settings.get("ytdlp_update_hour", 3),
            shared_client=control_bot.client if control_bot else None,
        )

    if control_bot:
        control_bot.start()
    if update_bot:
        update_bot.start()
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop)
    try:
        while not stopping:
            processed = False
            with operation_lock:
                with db.Session() as operation_session:
                    system_request = consume_system_action_details(operation_session)
                system_action = system_request.get("action") if system_request else None
                if not system_action:
                    processed = downloader.process_one()
            if system_action and system_action not in {"pause_10m", "restart", "update"}:
                logger.error("Se descartó una operación de sistema desconocida: %s", system_action)
                audit_system_action(system_request, "rejected", "Acción de sistema desconocida.")
            if system_action in {"pause_10m", "restart", "update"}:
                logger.warning("Operación de sistema solicitada: %s", system_action)
                scheduler.shutdown()
                if update_bot:
                    update_bot.close()
                if control_bot:
                    control_bot.close()
                if web_server:
                    web_server.should_exit = True
                if web_thread:
                    web_thread.join(timeout=5)
                session.close()
                if system_action == "pause_10m":
                    audit_system_action(system_request, "started", "Parada temporal solicitada durante 10 minutos.")
                    if os.name == "posix" and os.getenv("INVOCATION_ID") and shutil.which("systemd-run"):
                        active = subprocess.run(
                            ["systemctl", "--user", "is-active", "--quiet", "socialvault.service"],
                            check=False,
                        )
                        if active.returncode == 0:
                            subprocess.run(
                                ["systemctl", "--user", "stop", "socialvault-resume.timer"],
                                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            )
                            scheduled = subprocess.run(
                                [
                                    "systemd-run", "--user", "--unit=socialvault-resume",
                                    "--on-active=10m", "--collect",
                                    "systemctl", "--user", "start", "socialvault.service",
                                ],
                                check=False, capture_output=True, text=True,
                            )
                            if scheduled.returncode == 0:
                                stopped = subprocess.run(
                                    ["systemctl", "--user", "--no-block", "stop", "socialvault.service"],
                                    check=False, capture_output=True, text=True,
                                )
                                if stopped.returncode == 0:
                                    audit_system_action(
                                        system_request, "scheduled",
                                        "Servicio detenido; systemd lo iniciará automáticamente dentro de 10 minutos.",
                                    )
                                    raise SystemExit(0)
                                subprocess.run(
                                    ["systemctl", "--user", "stop", "socialvault-resume.timer"],
                                    check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                )
                            else:
                                logger.warning("No se pudo programar la reanudación con systemd: %s", scheduled.stderr.strip())
                    # Fallback for manual runs or systems without a user systemd service.
                    time.sleep(600)
                    audit_system_action(system_request, "completed", "Fin de la parada temporal.")
                elif system_action == "restart":
                    audit_system_action(system_request, "restarting", "Reinicio ordenado del proceso.")
                elif system_action == "update":
                    update_result = subprocess.run(
                        [sys.executable, "scripts/updater.py"],
                        cwd=Path(__file__).parent,
                    )
                    if update_result.returncode != 0:
                        audit_system_action(system_request, "failed", "La actualización falló; se restauró el commit anterior.")
                        logger.error("La actualización falló; se reiniciará la versión anterior.")
                        notifier.send(
                            "**SocialVault — actualización fallida**\n"
                            "Se ha restaurado la versión anterior. Revisa los logs.",
                            category="alerts",
                        )
                    else:
                        audit_system_action(system_request, "completed", "Actualización y pruebas completadas.")
                        notifier.send(
                            "**SocialVault — actualización completada**\n"
                            "La nueva versión superó las pruebas y se reiniciará el servicio.",
                            category="updates",
                        )
                preserve_instance_lock_for_exec(instance_lock)
                os.execv(sys.executable, [sys.executable, *sys.argv])
            low = int(settings.get("download_pause_min_seconds", settings["download_pause_seconds"]))
            high = int(settings.get("download_pause_max_seconds", settings["download_pause_seconds"]))
            time.sleep(random.uniform(low, high) if processed else 2)
    finally:
        scheduler.shutdown()
        if update_bot:
            update_bot.close()
        if control_bot:
            control_bot.close()
        if web_server:
            web_server.should_exit = True
        if web_thread:
            web_thread.join(timeout=5)
        session.close()


if __name__ == "__main__":
    main()
