from __future__ import annotations

import argparse
import os

import uvicorn
from dotenv import load_dotenv

from ..config import load_settings
from ..database.database import Database
from .app import create_app


def main():
    parser = argparse.ArgumentParser(description="SocialVault — biblioteca web")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()
    load_dotenv()
    settings = load_settings()
    host = args.host or settings.get("web_host", "127.0.0.1")
    port = args.port or int(settings.get("web_port", 8765))
    token = os.getenv("SOCIALVAULT_WEB_TOKEN")
    if host not in {"127.0.0.1", "localhost", "::1"} and not token:
        raise SystemExit("No se permite el acceso web no local sin SOCIALVAULT_WEB_TOKEN.")
    database = Database()
    database.initialize()
    app = create_app(
        settings["download_dir"],
        access_token=token if host not in {"127.0.0.1", "localhost", "::1"} else None,
        require_mount=settings.get("require_download_mount", False),
        mountpoint=settings.get("download_mountpoint"),
        session_factory=database.Session,
    )
    uvicorn.run(app, host=host, port=port, log_level=settings.get("log_level", "info").lower())


if __name__ == "__main__":
    main()
