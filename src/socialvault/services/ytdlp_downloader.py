from pathlib import Path
import logging

from yt_dlp import YoutubeDL

from ..utils.validators import safe_filename
from ..utils.helpers import sha256_file


class DownloadRateLimitError(RuntimeError):
    """La plataforma ha indicado que se deben detener temporalmente las peticiones."""


def _is_rate_limit_error(error: Exception) -> bool:
    message = str(error).lower()
    markers = (
        "http error 429", "too many requests", "rate limit", "rate-limit",
        "rate limited", "temporarily blocked", "please try again later",
        "request was throttled",
    )
    return any(marker in message for marker in markers)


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
        # El fallback best también permite formatos de imagen (jpg/webp) que
        # ofrecen extractores como Instagram para publicaciones fotográficas.
        return "bestvideo*+bestaudio/best"

    @staticmethod
    def _publication_folder(destination: Path, title: str | None, post_id: str) -> Path:
        clean_title = safe_filename(title or post_id, max_length=150)
        clean_id = safe_filename(post_id, max_length=50)
        folder = destination / f"{clean_title} [{clean_id}]"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    @staticmethod
    def _named_path(destination: Path, title: str | None, post_id: str, extension: str) -> Path:
        clean_title = safe_filename(title or post_id, max_length=150)
        clean_id = safe_filename(post_id, max_length=50)
        return destination / f"{clean_title} [{clean_id}].{extension.lstrip('.')}"

    def download(self, url: str, destination: str | Path, post_id: str, title: str | None = None, platform: str | None = None) -> dict:
        base_destination = Path(destination)
        base_destination.mkdir(parents=True, exist_ok=True)
        destination = self._publication_folder(base_destination, title, post_id)

        def hook(data):
            if self.progress_callback:
                self.progress_callback(data)

        opts = {
            "format": self._format(),
            "outtmpl": str(destination / "%(title).150B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "continuedl": True,
            "overwrites": False,
            "retries": int(self.settings.get("max_retries", 3)),
            "fragment_retries": int(self.settings.get("max_retries", 3)),
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": False,
            "merge_output_format": self.settings.get("preferred_format", "mp4"),
            "ffmpeg_location": self.settings.get("ffmpeg_location"),
        }
        cookie_setting = {
            "youtube": "youtube_cookies_file",
            "instagram": "instagram_cookies_file",
        }.get(platform)
        cookie_file = self.settings.get(cookie_setting) if cookie_setting else None
        if cookie_file:
            cookie_path = Path(cookie_file).expanduser()
            if not cookie_path.is_file():
                raise FileNotFoundError(f"No existe el archivo de cookies configurado: {cookie_path}")
            opts["cookiefile"] = str(cookie_path.resolve())
        opts.update(self.settings.get("ytdlp_options", {}))
        try:
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                prepared = Path(ydl.prepare_filename(info))
        except Exception as exc:
            if _is_rate_limit_error(exc):
                raise DownloadRateLimitError(
                    "La plataforma ha aplicado un límite temporal (HTTP 429/throttling). "
                    "SocialVault ha pausado esta tarea; no cambiará la IP ni intentará "
                    "eludir el límite. Espera antes de reanudar las descargas."
                ) from exc
            raise

        candidates = [
            p for p in destination.iterdir()
            if p.is_file() and p.suffix.lower() not in {".part", ".ytdl", ".json", ".txt", ".html"}
            and safe_filename(post_id) in p.name
        ]
        if prepared.exists() and prepared not in candidates:
            candidates.insert(0, prepared)
        if not candidates:
            raise RuntimeError("yt-dlp terminó sin producir un archivo multimedia verificable.")
        filename = candidates[0]
        if filename.stat().st_size <= 0:
            raise RuntimeError("El archivo descargado está vacío.")

        target = self._named_path(destination, title or info.get("title"), post_id, filename.suffix)
        if filename != target:
            if target.exists() and target.stat().st_size > 0:
                filename.unlink()
                filename = target
            else:
                if target.exists():
                    target.unlink()
                filename.rename(target)
                filename = target

        return {
            "path": str(filename),
            "size_bytes": filename.stat().st_size,
            "sha256": sha256_file(filename),
            "info": info,
        }
