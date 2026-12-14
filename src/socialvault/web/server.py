from __future__ import annotations

import argparse

import uvicorn

from ..config import load_settings
from .app import create_app


def main():
    parser = argparse.ArgumentParser(description="SocialVault — biblioteca web")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()
    settings = load_settings()
    host = args.host or settings.get("web_host", "127.0.0.1")
    port = args.port or int(settings.get("web_port", 8765))
    app = create_app(settings["download_dir"], require_mount=settings.get("require_download_mount", False), mountpoint=settings.get("download_mountpoint"))
    uvicorn.run(app, host=host, port=port, log_level=settings.get("log_level", "info").lower())


if __name__ == "__main__":
    main()
