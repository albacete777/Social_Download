from pathlib import Path
from ..utils.validators import safe_filename
from .content_classifier import content_folder

SUPPORTED_PLATFORMS = {"instagram", "youtube", "tiktok"}


def creator_directory(name: str) -> Path:
    """Return the local support/history path without creating unused media folders."""
    return Path("creators") / safe_filename(name)


def download_directory(
    root: str | Path,
    creator_name: str,
    platform: str,
    content_type: str | None = None,
) -> Path:
    """Return the canonical media directory under the configured library root."""
    platform = (platform or "").lower()
    folder = content_folder(platform, content_type)
    destination = Path(root).expanduser() / safe_filename(creator_name) / platform / folder
    destination.mkdir(parents=True, exist_ok=True)
    return destination
