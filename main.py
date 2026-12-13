from pathlib import Path
import argparse, sys, time, signal
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from sqlalchemy import select
from dotenv import load_dotenv
sys.path.insert(0, str(Path(__file__).parent / "src"))
from socialvault.config import load_settings
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel
from socialvault.utils.logger import configure_logging
from socialvault.utils.validators import validate_channel_url
from socialvault.services.file_manager import creator_directory
from socialvault.services.history_logger import HistoryLogger
from socialvault.services.discord import DiscordNotifier
from socialvault.core.monitor import Monitor
from socialvault.core.download_manager import DownloadManager
from socialvault.core.scheduler import Scheduler
from socialvault.services.statistics import collect_stats
from socialvault.services.backup import create_backup

console = Console()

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
    parser.add_argument("--statistics", action="store_true")
    parser.add_argument("--download-history", action="store_true")
    args = parser.parse_args()
    settings = load_settings()
    logger = configure_logging(settings["log_level"])
    db = Database()
    db.initialize()
    session = db.Session()
    notifier = DiscordNotifier(settings["discord_enabled"])
    monitor = Monitor(session, logger)
    if args.add_channel:
        name = console.input("Nombre del creador: ").strip()
        url = console.input("URL del canal: ").strip()
        try:
            add_channel(session, name, url)
            console.print("[green]Canal añadido.[/green]")
        except Exception as exc:
            console.print(f"[red]{exc}[/red]")
        return
    if args.list_creators:
        for creator in session.scalars(select(Creator)):
            console.print(f"[bold]{creator.name}[/bold] — {len(creator.channels)} canales")
        return
    if args.check_now:
        monitor.check_all()
        return
    if args.backup:
        console.print(f"Backup creado: {create_backup(db)}")
        return
    if args.statistics or args.status:
        stats = collect_stats(session)
        table = Table(title="SocialVault — estadísticas")
        table.add_column("Métrica"); table.add_column("Valor", justify="right")
        for key, value in stats.items(): table.add_row(key, str(value))
        console.print(table)
        return
    if args.maintenance:
        console.print("Mantenimiento básico: no se realizan acciones destructivas automáticamente.")
        return
    if args.download_history:
        console.print("El descubrimiento histórico disponible se procesa mediante la cola. Ejecuta el monitor para encolarlo.")
        monitor.check_all()
    console.print(Panel("SocialVault iniciado. Ctrl+C para detener.", title="SocialVault"))
    scheduler = Scheduler(monitor, settings["monitor_interval_seconds"])
    downloader = DownloadManager(session, settings, logger, notifier)
    scheduler.start()
    stopping = False
    def stop(*_):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGINT, stop)
    if hasattr(signal, "SIGTERM"): signal.signal(signal.SIGTERM, stop)
    try:
        while not stopping:
            downloader.process_one()
            time.sleep(max(1, settings["download_pause_seconds"]))
    finally:
        scheduler.shutdown()
        session.close()

if __name__ == "__main__":
    main()
