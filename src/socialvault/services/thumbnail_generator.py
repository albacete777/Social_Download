from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageOps


def generate_thumbnail(publication_dir: str | Path, media_path: str | Path, ffmpeg_location: str | None = None) -> Path | None:
    """Create one reusable 640px preview for a publication; never fail a download."""
    folder = Path(publication_dir)
    source = Path(media_path)
    target = folder / "miniatura.jpg"
    if target.is_file() and target.stat().st_size:
        return target

    try:
        if source.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((640, 640))
                image.save(target, format="JPEG", quality=86, optimize=True)
            return target

        ffmpeg = str(ffmpeg_location) if ffmpeg_location else "ffmpeg"
        subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                "-ss", "00:00:01", "-i", str(source),
                "-frames:v", "1", "-vf", "scale='min(640,iw)':-2",
                "-q:v", "3", str(target),
            ],
            check=True,
            timeout=30,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        return target if target.is_file() and target.stat().st_size else None
    except Exception:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        return None
