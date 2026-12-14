"""Canonical content classification shared by discovery and download paths."""
from __future__ import annotations

from urllib.parse import urlsplit

CONTENT_FOLDERS = {
    "youtube": {"videos": "videos", "shorts": "shorts"},
    "instagram": {"reels": "reels", "publicaciones": "publicaciones"},
    "tiktok": {"videos": "videos"},
}
DEFAULT_CONTENT_TYPES = {
    "youtube": "videos",
    "instagram": "publicaciones",
    "tiktok": "videos",
}


def classify_content_type(platform: str, url: str | None, metadata: dict | None = None) -> str:
    """Classify by platform URL semantics and extractor metadata, never duration."""
    platform = (platform or "").strip().lower()
    if platform not in CONTENT_FOLDERS:
        raise ValueError(f"Plataforma no admitida: {platform}")
    metadata = metadata or {}
    path = urlsplit(url or "").path.lower()
    if platform == "youtube":
        return "shorts" if metadata.get("is_short") is True or "/shorts/" in path else "videos"
    if platform == "instagram":
        return "reels" if "/reel/" in path or "/reels/" in path else "publicaciones"
    return "videos"


def content_folder(platform: str, content_type: str | None) -> str:
    """Resolve a validated content type to its on-disk folder."""
    platform = (platform or "").lower()
    folders = CONTENT_FOLDERS.get(platform)
    if folders is None:
        raise ValueError(f"Plataforma no admitida: {platform}")
    selected = content_type or DEFAULT_CONTENT_TYPES[platform]
    if selected not in folders:
        raise ValueError(f"Tipo de contenido no válido para {platform}: {selected}")
    return folders[selected]
