from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

VIDEO_EXTENSIONS = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
PLATFORM_CONTENT = {
    "youtube": {"videos", "shorts"},
    "instagram": {"reels", "publicaciones"},
    "tiktok": {"videos"},
}


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _read_metadata(media_path: Path, library_root: Path | None = None) -> dict:
    sidecar = media_path.with_suffix(".json")
    if sidecar.is_symlink() or (library_root is not None and not _inside(sidecar, library_root)):
        return {}
    if not sidecar.is_file():
        return {}
    try:
        value = json.loads(sidecar.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _publication_id(folder_name: str, metadata: dict) -> str | None:
    if metadata.get("id"):
        return str(metadata["id"])
    match = re.search(r"\[([^\]]+)\]$", folder_name)
    return match.group(1) if match else None


def scan_library(root: str | Path) -> list[dict]:
    """Read the canonical creator/platform/type/publication directory layout."""
    library_root = Path(root).expanduser().resolve()
    if not library_root.is_dir():
        return []

    publications = []
    for creator_dir in sorted(library_root.iterdir(), key=lambda p: p.name.casefold()):
        if not creator_dir.is_dir() or creator_dir.name.startswith("."):
            continue
        for platform, content_types in PLATFORM_CONTENT.items():
            platform_dir = creator_dir / platform
            if not platform_dir.is_dir() or not _inside(platform_dir, library_root):
                continue
            for content_type in content_types:
                type_dir = platform_dir / content_type
                if not type_dir.is_dir() or not _inside(type_dir, library_root):
                    continue
                for publication_dir in sorted(type_dir.iterdir(), key=lambda p: p.name.casefold()):
                    if (
                        not publication_dir.is_dir()
                        or publication_dir.name.startswith(".")
                        or not _inside(publication_dir, library_root)
                    ):
                        continue
                    media_files = [
                        item for item in sorted(publication_dir.iterdir(), key=lambda p: p.name.casefold())
                        if item.is_file() and item.name != "miniatura.jpg" and _inside(item, library_root)
                        and item.suffix.lower() in VIDEO_EXTENSIONS | IMAGE_EXTENSIONS and item.stat().st_size > 0
                    ]
                    if not media_files:
                        continue

                    metadata_by_file = [_read_metadata(item, library_root) for item in media_files]
                    metadata = next((item for item in metadata_by_file if item), {})
                    media = []
                    for item in media_files:
                        item_metadata = _read_metadata(item, library_root)
                        kind = "image" if item.suffix.lower() in IMAGE_EXTENSIONS else "video"
                        relative = item.relative_to(library_root).as_posix()
                        media.append({
                            "name": item.name,
                            "kind": kind,
                            "url": "/media/" + quote(relative, safe="/"),
                            "relative_path": relative,
                            "size_bytes": item.stat().st_size,
                        })

                    title = metadata.get("title") or re.sub(r"\s+\[[^\]]+\]$", "", publication_dir.name)
                    thumbnail_file = publication_dir / "miniatura.jpg"
                    thumbnail = ("/media/" + quote(thumbnail_file.relative_to(library_root).as_posix(), safe="/")) if thumbnail_file.is_file() and _inside(thumbnail_file, library_root) else next((item["url"] for item in media if item["kind"] == "image"), None)
                    publications.append({
                        "id": _publication_id(publication_dir.name, metadata),
                        "creator": creator_dir.name,
                        "platform": platform,
                        "content_type": content_type,
                        "title": str(title),
                        "description": metadata.get("description") or "",
                        "original_url": metadata.get("original_url") or metadata.get("webpage_url") or "",
                        "published_at": metadata.get("published_at") or metadata.get("upload_date") or "",
                        "status": "DOWNLOADED",
                        "thumbnail_url": thumbnail,
                        "folder": publication_dir.relative_to(library_root).as_posix(),
                        "media": media,
                    })

    publications.sort(
        key=lambda item: (
            item["creator"].casefold(),
            item["platform"],
            item["content_type"],
            item["title"].casefold(),
        )
    )
    return publications
