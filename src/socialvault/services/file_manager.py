from pathlib import Path
from ..utils.validators import safe_filename

def creator_directory(name: str) -> Path:
    path = Path("creators") / safe_filename(name)
    path.mkdir(parents=True, exist_ok=True)
    for platform, folders in {
        "instagram": ["videos","publicaciones","stories"],
        "youtube": ["videos","publicaciones","shorts"],
        "tiktok": ["videos","publicaciones"],
    }.items():
        for folder in folders:
            (path / platform / folder).mkdir(parents=True, exist_ok=True)
    for platform in ("instagram","youtube","tiktok"):
        (path / "fotos_de_perfil" / platform).mkdir(parents=True, exist_ok=True)
    return path
