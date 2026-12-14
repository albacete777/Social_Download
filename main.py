from pathlib import Path
import argparse, sys, time, signal, random, os, threading
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from sqlalchemy import select
from dotenv import load_dotenv
sys.path.insert(0, str(Path(__file__).parent / "src"))
from socialvault.config import load_settings
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Download, Post
from socialvault.utils.logger import configure_logging
from socialvault.utils.validators import validate_channel_url, normalize_title
from socialvault.services.file_manager import creator_directory
from socialvault.services.history_logger import HistoryLogger
from socialvault.services.discord import DiscordNotifier
from socialvault.services.discord_update_bot import YtDlpUpdateBot
from socialvault.core.monitor import Monitor
from socialvault.core.download_manager import DownloadManager
from socialvault.core.queue_manager import QueueManager
from socialvault.core.scheduler import Scheduler
from socialvault.services.statistics import collect_stats, format_updates_report
from socialvault.services.library_migration import migrate_download_library
from socialvault.services.backup import create_backup
from socialvault.services.file_renamer import rename_download

console = Console()


def add_channel(session, creator_name, url):
    platform, url = validate_channel_url(url)
    creator = session.scalar(select(Creator).where(Creator.name == creator_name))
    if not creator:
        creator = Creator(name=creator_name)
        session.add(creator)
        session.flush()
        creator_directory(creator_name)
        HistoryLogger(creator_directory(creator_name)).log(
            "INFO", f"Creador registrado: {creator_name}"
        )
    if session.scalar(select(Channel).where(Channel.platform == platform, Channel.url == url)):
        raise ValueError("Ese canal ya está registrado.")
    channel = Channel(creator_id=creator.id, platform=platform, url=url)
    session.add(channel)
    session.commit()
    HistoryLogger(creator_directory(creator_name)).log(
        "INFO", f"Canal añadido: {url}", f"Plataforma: {platform}"
    )


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="SocialVault — monitor y archivo multimedia")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--check-now", action="store_true")
    parser.add_argument("--add-channel", action="store_true")
    parser.add_argument("--list-creators", action="store_true")
    parser.add_argument("--maintenance", action="store_true")
    parser.add_argument("--backup", action="store_true")
    parser.add_argument("--statistics", action="store_true")
    parser.add_argument("--download-history", action="store_true")
    args = parser.parse_args()
    settings = load_settings()
    logger = configure_logging(settings["log_level"])
    db = Database()
    db.initialize()
    session = db.Session()
    notifier = DiscordNotifier(settings["discord_enabled"], mode=settings.get("discord_webhook_mode", "single"))
    operation_lock = threading.Lock()

    def run_monitor(force=False):
        # Cada ejecución del monitor usa su propia sesión: SQLAlchemy Session no
        # debe compartirse entre el hilo del scheduler y el hilo de descargas.
        with operation_lock:
            with db.Session() as scan_session:
                Monitor(scan_session, logger, settings).check_all(force=force)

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

    if args.backup:
        console.print(f"Backup creado: {create_backup(db)}")
        session.close()
        return

    if args.statistics or args.status:
        stats = collect_stats(session)
        table = Table(title="SocialVault — estadísticas")
        table.add_column("Métrica")
        table.add_column("Valor", justify="right")
        for key, value in stats.items():
            table.add_row(key, str(value))
        console.print(table)
        session.close()
        return

    if args.maintenance:
        console.print("Mantenimiento básico: no se realizan acciones destructivas automáticamente.")
        session.close()
        return

    # Recupera tareas interrumpidas por un apagado o reinicio inesperado.
    QueueManager(session).recover()

    if args.download_history:
        console.print("Buscando publicaciones disponibles en los perfiles registrados...")
        run_monitor()

    # Primera exploración inmediata con los intervalos normales.
    run_monitor()

    # Actualiza específicamente la clasificación de Shorts en canales YouTube,
    # incluso si el intervalo normal de monitorización aún no ha vencido.
    with operation_lock:
        with db.Session() as shorts_session:
            shorts_monitor = Monitor(shorts_session, logger, settings)
            youtube_channels = list(shorts_session.scalars(
                select(Channel).where(
                    Channel.active.is_(True),
                    Channel.platform == "youtube",
                )
            ))
            for youtube_channel in youtube_channels:
                try:
                    shorts_monitor.check_channel(youtube_channel)
                except Exception:
                    logger.exception(
                        "No se pudo actualizar la clasificación de Shorts de %s",
                        youtube_channel.url,
                    )
                    shorts_session.rollback()

    migration = migrate_download_library(session, settings["download_dir"], logger)
    if any(migration.values()):
        logger.info(
            "Migración de descargas: %s movidas, %s recuperadas, %s omitidas.",
            migration["moved"], migration["recovered"], migration["skipped"],
        )
    console.print(Panel("SocialVault iniciado. Ctrl+C para detener.", title="SocialVault"))
    def send_hourly_updates_report():
        # Sesión independiente para no compartir SQLAlchemy entre hilos.
        with db.Session() as report_session:
            report = format_updates_report(collect_stats(report_session))
        notifier.send(report, category="updates")

    scheduler = Scheduler(
        run_monitor,
        settings["monitor_interval_seconds"],
        updates_report=send_hourly_updates_report,
    )
    downloader = DownloadManager(session, settings, logger, notifier)
    scheduler.start()
    update_bot = None
    if settings.get("ytdlp_auto_update_check", True) and settings.get("discord_update_bot_enabled") and os.getenv("DISCORD_BOT_TOKEN") and settings.get("discord_update_channel_id"):
        update_bot = YtDlpUpdateBot(os.getenv("DISCORD_BOT_TOKEN"), settings["discord_update_channel_id"], settings.get("ytdlp_update_check_interval_seconds", 21600), operation_lock=operation_lock, update_hour=settings.get("ytdlp_update_hour", 3))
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
            with operation_lock:
                processed = downloader.process_one()
            low = int(settings.get("download_pause_min_seconds", settings["download_pause_seconds"]))
            high = int(settings.get("download_pause_max_seconds", settings["download_pause_seconds"]))
            time.sleep(random.uniform(low, high) if processed else 2)
    finally:
        scheduler.shutdown()
        if update_bot:
            update_bot.close()
        session.close()


if __name__ == "__main__":
    main()
