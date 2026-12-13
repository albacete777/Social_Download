from pathlib import Path
try:
    from yt_dlp import YoutubeDL
except ImportError:  # permite importar el paquete y ejecutar pruebas sin instalar extras
    class YoutubeDL:  # pragma: no cover - solo se usa si falta la dependencia real
        def __init__(self, *args, **kwargs):
            raise RuntimeError("yt-dlp no está instalado. Ejecuta: pip install -r requirements.txt")
from ..utils.validators import safe_filename
from ..utils.helpers import sha256_file
import logging

class YtDlpDownloader:
    def __init__(self, settings: dict, progress_callback=None):
        self.settings = settings
        self.progress_callback = progress_callback
        self.logger = logging.getLogger("socialvault.download")

    def _format(self):
        quality = self.settings.get("quality", "best")
        if quality == "1080p":
            return "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"
        if quality == "720p":
            return "bestvideo[height<=720]+bestaudio/best[height<=720]/best"
        return "bestvideo*+bestaudio/best"

    def download(self, url: str, destination: str | Path, post_id: str) -> dict:
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        def hook(data):
            if self.progress_callback:
                self.progress_callback(data)
        opts = {
            "format": self._format(),
            "outtmpl": str(destination / f"{safe_filename(post_id)}.%(ext)s"),
            "noplaylist": True, "continuedl": True, "overwrites": False,
            "retries": int(self.settings.get("max_retries", 3)),
            "fragment_retries": int(self.settings.get("max_retries", 3)),
            "progress_hooks": [hook],
            "quiet": True, "no_warnings": False,
            "merge_output_format": self.settings.get("preferred_format", "mp4"),
            "ffmpeg_location": self.settings.get("ffmpeg_location"),
        }
        opts.update(self.settings.get("ytdlp_options", {}))
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = Path(ydl.prepare_filename(info))
            if not filename.exists():
                candidates = list(destination.glob(f"{safe_filename(post_id)}.*"))
                candidates = [p for p in candidates if p.suffix not in {".part", ".ytdl"}]
                if not candidates:
                    raise RuntimeError("yt-dlp terminó sin producir un archivo verificable.")
                filename = candidates[0]
            if filename.stat().st_size <= 0:
                raise RuntimeError("El archivo descargado está vacío.")
            return {
                "path": str(filename), "size_bytes": filename.stat().st_size,
                "sha256": sha256_file(filename), "info": info,
            }
