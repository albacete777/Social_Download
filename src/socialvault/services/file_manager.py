from pathlib import Path
from ..utils.validators import safe_filename
from .content_classifier import content_folder

SUPPORTED_PLATFORMS = {"instagram", "youtube", "tiktok"}


def creator_directory(name: str) -> Path:
    """Create the local creator support directory."""
    path = Path("creators") / safe_filename(name)
    path.mkdir(parents=True, exist_ok=True)
    for platform, folders in {
        "instagram": ["reels", "publicaciones"],
        "youtube": ["videos", "shorts"],
        "tiktok": ["videos"],
    }.items():
        for folder in folders:
            (path / platform / folder).mkdir(parents=True, exist_ok=True)
    for platform in SUPPORTED_PLATFORMS:
        (path / "fotos_de_perfil" / platform).mkdir(parents=True, exist_ok=True)
    return path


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
