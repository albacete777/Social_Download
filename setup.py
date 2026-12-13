from pathlib import Path
import json
import os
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


def choose_download_directory(settings):
    """Solicita, valida y guarda la carpeta raíz de vídeos."""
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

        try:
            destination.mkdir(parents=True, exist_ok=True)
            # Comprueba que SocialVault puede escribir en la ubicación elegida.
            with tempfile.NamedTemporaryFile(
                prefix=".socialvault-write-test-",
                dir=destination,
                delete=True,
            ):
                pass
        except OSError as exc:
            console.print(f"[red]No se puede escribir en esa carpeta: {exc}[/red]")
            if not Confirm.ask("¿Quieres probar otra ubicación?", default=True):
                raise SystemExit("Instalación cancelada: carpeta de vídeos no válida.")
            continue

        settings["download_dir"] = str(destination)
        console.print(f"[green]Los vídeos se guardarán en: {destination}[/green]")
        return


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
        }

    choose_download_directory(settings)
    settings_path.write_text(
        json.dumps(settings, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    envfile = ROOT / ".env"
    if not envfile.exists():
        envfile.write_text("DISCORD_WEBHOOK_URL=\n", encoding="utf-8")
    if Confirm.ask("¿Configurar notificaciones Discord?", default=False):
        webhook = Prompt.ask("Webhook (se guardará en .env)", password=True)
        if webhook.startswith("https://discord.com/api/webhooks/") or webhook.startswith("https://discordapp.com/api/webhooks/"):
            envfile.write_text(f"DISCORD_WEBHOOK_URL={webhook}\n", encoding="utf-8")
        else:
            console.print("[yellow]Formato no reconocido; no se ha guardado.[/yellow]")

    console.print("[green]Instalación de dependencias y configuración completadas.[/green]")
    console.print(f"Carpeta de vídeos: {settings['download_dir']}")
    console.print(f"Ejecuta: {python} main.py")


if __name__ == "__main__":
    main()
