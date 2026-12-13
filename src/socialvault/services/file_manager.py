from pathlib import Path
from ..utils.validators import safe_filename

SUPPORTED_PLATFORMS = {"instagram", "youtube", "tiktok"}


def creator_directory(name: str) -> Path:
    path = Path("creators") / safe_filename(name)
    path.mkdir(parents=True, exist_ok=True)
    for platform, folders in {
        "instagram": ["videos", "publicaciones", "stories"],
        "youtube": ["videos", "publicaciones", "shorts"],
        "tiktok": ["videos", "publicaciones"],
    }.items():
        for folder in folders:
            (path / platform / folder).mkdir(parents=True, exist_ok=True)
    for platform in SUPPORTED_PLATFORMS:
        (path / "fotos_de_perfil" / platform).mkdir(parents=True, exist_ok=True)
    return path


def download_directory(root: str | Path, creator_name: str, platform: str) -> Path:
    """Devuelve la carpeta de vídeos para un creador dentro de la raíz configurada."""
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Plataforma no admitida: {platform}")
    destination = Path(root).expanduser() / safe_filename(creator_name) / platform / "videos"
    destination.mkdir(parents=True, exist_ok=True)
    return destination
