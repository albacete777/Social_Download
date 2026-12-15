#!/usr/bin/env python3
"""Install or remove SocialVault automatic startup for the current user."""
from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "main.py"
def current_python() -> Path:
    """Keep the virtualenv executable path instead of resolving its symlink."""
    return Path(os.path.abspath(sys.executable))


PYTHON = current_python()
APP_NAME = "SocialVault"


def run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, check=False, capture_output=True, text=True)


def windows_startup_file() -> Path:
    appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    return appdata / "Microsoft/Windows/Start Menu/Programs/Startup" / "SocialVault.cmd"


def macos_agent_file() -> Path:
    return Path.home() / "Library/LaunchAgents/com.socialvault.autostart.plist"


def linux_service_file() -> Path:
    return Path.home() / ".config/systemd/user/socialvault.service"


def install_windows() -> None:
    target = windows_startup_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    python = str(PYTHON).replace('"', '""')
    root = str(ROOT).replace('"', '""')
    main = str(MAIN).replace('"', '""')
    target.write_text(
        "@echo off\r\n"
        f'cd /d "{root}"\r\n'
        f'start "SocialVault" /min "{python}" "{main}"\r\n',
        encoding="utf-8",
    )
    print(f"Inicio automático instalado: {target}")
    print("SocialVault se iniciará minimizado cuando inicies sesión en Windows.")


def install_macos() -> None:
    import plistlib

    target = macos_agent_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    log = ROOT / "logs" / "autostart.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    label = "com.socialvault.autostart"
    data = {
        "Label": label,
        "ProgramArguments": [str(PYTHON), str(MAIN)],
        "WorkingDirectory": str(ROOT),
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
    }
    target.write_bytes(plistlib.dumps(data))
    uid = str(os.getuid())
    run(["launchctl", "bootout", f"gui/{uid}", str(target)])
    result = run(["launchctl", "bootstrap", f"gui/{uid}", str(target)])
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "launchctl no pudo cargar el agente.")
    print(f"Inicio automático instalado: {target}")
    print("SocialVault se iniciará al iniciar sesión y launchd lo reiniciará si se cierra inesperadamente.")


def systemd_escape_path(value: str) -> str:
    """Escape a filesystem path for non-command systemd unit directives."""
    return (
        value.replace("\\", "\\\\")
        .replace(" ", "\\x20")
        .replace("\\t", "\\x09")
        .replace("\\n", "\\x0a")
        .replace("\\r", "\\x0d")
    )


def systemd_quote(value: str) -> str:
    """Quote one argument in systemd's ExecStart command-line syntax."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def install_linux() -> None:
    target = linux_service_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    log_dir = ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    unit = (
        "[Unit]\n"
        "Description=SocialVault background monitor and downloader\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n\n"
        "[Service]\n"
        "Type=simple\n"
        f"WorkingDirectory={systemd_escape_path(str(ROOT))}\n"
        f"ExecStart={systemd_quote(str(PYTHON))} {systemd_quote(str(MAIN))}\n"
        "Restart=always\n"
        "RestartSec=10\n"
        "StandardOutput=journal\n"
        "StandardError=journal\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )
    target.write_text(unit, encoding="utf-8")
    run(["systemctl", "--user", "daemon-reload"])
    result = run(["systemctl", "--user", "enable", "--now", "socialvault.service"])
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "systemctl no pudo activar el servicio.")
    print(f"Inicio automático instalado: {target}")
    print("Servicio habilitado para iniciar con tu sesión y reiniciarse si falla.")
    print('Para iniciarlo también al arrancar el equipo sin iniciar sesión, ejecuta: sudo loginctl enable-linger "$USER"')


def remove() -> None:
    system = platform.system()
    if system == "Windows":
        target = windows_startup_file()
        target.unlink(missing_ok=True)
    elif system == "Darwin":
        target = macos_agent_file()
        run(["launchctl", "bootout", f"gui/{os.getuid()}", str(target)])
        target.unlink(missing_ok=True)
    elif system == "Linux":
        target = linux_service_file()
        run(["systemctl", "--user", "disable", "--now", "socialvault.service"])
        target.unlink(missing_ok=True)
        run(["systemctl", "--user", "daemon-reload"])
    else:
        raise RuntimeError(f"Sistema operativo no compatible: {system}")
    print("Se ha eliminado la configuración de inicio automático.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Configura el inicio automático de SocialVault.")
    parser.add_argument("--remove", action="store_true", help="Desinstala el inicio automático.")
    args = parser.parse_args()

    if not MAIN.is_file():
        parser.error(f"No se encuentra main.py en {ROOT}")
    if not PYTHON.is_file():
        parser.error(f"No se encuentra el intérprete Python: {PYTHON}")

    try:
        if args.remove:
            remove()
        else:
            system = platform.system()
            if system == "Windows":
                install_windows()
            elif system == "Darwin":
                install_macos()
            elif system == "Linux":
                install_linux()
            else:
                raise RuntimeError(f"Sistema operativo no compatible: {system}")
    except (OSError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
