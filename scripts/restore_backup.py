#!/usr/bin/env python3
"""Restore a verified SocialVault backup while the application is stopped."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from socialvault.services.backup import restore_backup


def main() -> int:
    parser = argparse.ArgumentParser(description="Restaurar una copia de seguridad de SocialVault.")
    parser.add_argument("backup", help="Archivo socialvault-*.sqlite3")
    parser.add_argument("--config", help="ZIP opcional de configuración no secreta")
    parser.add_argument("--database", default=str(ROOT / "socialvault.sqlite3"))
    parser.add_argument("--config-dir", default=str(ROOT / "config"))
    args = parser.parse_args()

    backup = Path(args.backup).expanduser().resolve()
    config_archive = Path(args.config).expanduser().resolve() if args.config else backup.with_suffix(".config.zip")
    if not config_archive.is_file():
        config_archive = None

    if sys.platform.startswith("linux") and shutil.which("systemctl"):
        status = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", "socialvault.service"],
            check=False,
        )
        if status.returncode == 0:
            print("SocialVault sigue activo. Detén el servicio antes de restaurar:")
            print("  systemctl --user stop socialvault.service")
            return 2

    print(f"Copia SQLite: {backup}")
    print(f"Base de datos de destino: {Path(args.database).expanduser()}")
    print(f"Configuración no secreta: {config_archive or 'no se restaurará'}")
    print("La configuración .env, cookies y tokens nunca se restauran desde el ZIP.")
    confirmation = input("Escribe RESTAURAR para continuar: ").strip()
    if confirmation != "RESTAURAR":
        print("Restauración cancelada.")
        return 1

    try:
        safety = restore_backup(
            args.database,
            backup,
            config_archive=config_archive,
            config_dir=args.config_dir,
        )
    except Exception as exc:
        print(f"Error al restaurar: {exc}", file=sys.stderr)
        return 1

    print("Restauración completada.")
    if safety:
        print(f"Copia anterior conservada en: {safety}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
