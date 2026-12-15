from __future__ import annotations

import base64
import hmac
import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from sqlalchemy import select

from ..database.models import Post, QueueTask, Channel, Creator

from .scanner import VIDEO_EXTENSIONS, IMAGE_EXTENSIONS, scan_library
from ..services.storage_guard import storage_mount_error

CHUNK_SIZE = 1024 * 1024
WEB_ROOT = Path(__file__).resolve().parent


def _stream_file(path: Path, start: int, length: int):
    with path.open("rb") as handle:
        handle.seek(start)
        remaining = length
        while remaining:
            chunk = handle.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _authorized(request: Request, token: str) -> bool:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        supplied = header[7:].strip()
    elif header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:], validate=True).decode("utf-8")
            _, supplied = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return False
    else:
        return False
    return hmac.compare_digest(supplied, token)


def create_app(
    download_root: str | Path,
    access_token: str | None = None,
    require_mount: bool = False,
    mountpoint: str | Path | None = None,
    session_factory=None,
) -> FastAPI:
    root = Path(download_root).expanduser().resolve()

    def storage_available() -> bool:
        return storage_mount_error(
            root,
            {"require_download_mount": require_mount, "download_mountpoint": mountpoint},
        ) is None
    app = FastAPI(title="SocialVault Library", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def protect_remote_access(request: Request, call_next):
        if access_token and not _authorized(request, access_token):
            return JSONResponse(
                {"detail": "Autenticación requerida"},
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="SocialVault Library"'},
            )
        return await call_next(request)

    @app.get("/")
    async def index():
        return FileResponse(WEB_ROOT / "static" / "library.html", media_type="text/html")

    @app.get("/api/health")
    async def health():
        return {
            "status": "ok",
            "library_available": root.is_dir() and storage_available(),
            "storage_mounted": storage_available(),
            "storage_error": storage_mount_error(
                root,
                {"require_download_mount": require_mount, "download_mountpoint": mountpoint},
            ),
            "library_root": str(root),
        }

    @app.get("/api/library")
    async def library():
        if not storage_available():
            return {"items": []}
        items = scan_library(root)
        if session_factory is None:
            return {"items": items}

        by_identity = {
            (item["platform"], item["creator"], str(item.get("id") or "")): item
            for item in items
        }
        with session_factory() as session:
            records = session.execute(
                select(Post, QueueTask, Channel, Creator)
                .join(QueueTask, QueueTask.post_id == Post.id)
                .join(Channel, Channel.id == Post.channel_id)
                .join(Creator, Creator.id == Channel.creator_id)
            ).all()
            for post, task, _channel, creator in records:
                identity = (post.platform, creator.name, str(post.original_id))
                status = "DOWNLOADED" if task.status == "DONE" else task.status
                existing = by_identity.get(identity)
                if existing is not None:
                    existing["status"] = status
                    existing["error"] = task.error or ""
                    continue
                item = {
                    "id": str(post.original_id),
                    "creator": creator.name,
                    "platform": post.platform,
                    "content_type": post.content_type or (
                        "publicaciones" if post.platform == "instagram" else "videos"
                    ),
                    "title": post.title or str(post.original_id),
                    "description": post.description or "",
                    "original_url": post.url or "",
                    "published_at": post.published_at or "",
                    "status": status,
                    "error": task.error or "",
                    "thumbnail_url": None,
                    "folder": "",
                    "media": [],
                }
                items.append(item)
                by_identity[identity] = item
        items.sort(key=lambda item: (
            item["creator"].casefold(), item["platform"], item["content_type"], item["title"].casefold()
        ))
        return {"items": items}

    @app.get("/media/{relative_path:path}")
    async def media(relative_path: str, request: Request):
        if not storage_available():
            raise HTTPException(status_code=503, detail="El disco de descargas no está montado.")
        candidate = (root / relative_path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            raise HTTPException(status_code=404, detail="Archivo no encontrado")
        if not candidate.is_file() or candidate.suffix.lower() not in VIDEO_EXTENSIONS | IMAGE_EXTENSIONS:
            raise HTTPException(status_code=404, detail="Archivo no encontrado")

        size = candidate.stat().st_size
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        range_header = request.headers.get("range")
        headers = {
            "Accept-Ranges": "bytes",
            "Content-Disposition": "inline",
            "Cache-Control": "private, max-age=300",
        }
        if not range_header:
            headers["Content-Length"] = str(size)
            return StreamingResponse(_stream_file(candidate, 0, size), media_type=content_type, headers=headers)

        try:
            unit, value = range_header.split("=", 1)
            if unit.strip() != "bytes":
                raise ValueError
            first, last = value.split("-", 1)
            if first:
                start = int(first)
                end = int(last) if last else size - 1
            else:
                suffix_length = int(last)
                start = max(0, size - suffix_length)
                end = size - 1
            if start < 0 or start >= size or end < start:
                raise ValueError
            end = min(end, size - 1)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=416,
                detail="Rango no válido",
                headers={"Content-Range": f"bytes */{size}"},
            )

        length = end - start + 1
        headers.update({
            "Content-Length": str(length),
            "Content-Range": f"bytes {start}-{end}/{size}",
        })
        return StreamingResponse(
            _stream_file(candidate, start, length),
            status_code=206,
            media_type=content_type,
            headers=headers,
        )

    return app
