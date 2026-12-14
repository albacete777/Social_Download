from pathlib import Path
import hashlib
import logging
import shutil
import tempfile

from yt_dlp import YoutubeDL

from ..utils.validators import safe_filename, normalize_title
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
    MEDIA_EXCLUDED = {".part", ".ytdl", ".json", ".txt", ".html", ".description"}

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

    @staticmethod
    def _publication_folder(destination: Path, title: str | None, post_id: str) -> Path:
        clean_title = safe_filename(normalize_title(title) or post_id, max_length=150)
        clean_id = safe_filename(post_id, max_length=50)
        return destination / f"{clean_title} [{clean_id}]"

    @staticmethod
    def _named_path(destination: Path, title: str | None, post_id: str, extension: str) -> Path:
        clean_title = safe_filename(normalize_title(title) or post_id, max_length=150)
        clean_id = safe_filename(post_id, max_length=50)
        return destination / f"{clean_title} [{clean_id}].{extension.lstrip('.')}"

    def _media_candidates(self, staging: Path, post_id: str) -> list[Path]:
        clean_id = safe_filename(post_id, max_length=50)
        return [
            path for path in staging.rglob("*")
            if path.is_file()
            and path.suffix.lower() not in self.MEDIA_EXCLUDED
            and (clean_id in path.name or clean_id in path.parent.name)
            and path.stat().st_size > 0
        ]

    def download(
        self,
        url: str,
        destination: str | Path,
        post_id: str,
        title: str | None = None,
        platform: str | None = None,
    ) -> dict:
        base_destination = Path(destination).expanduser()
        base_destination.mkdir(parents=True, exist_ok=True)

        def hook(data):
            if self.progress_callback:
                self.progress_callback(data)

        cookie_setting = {
            "youtube": "youtube_cookies_file",
            "instagram": "instagram_cookies_file",
        }.get(platform)
        cookie_file = self.settings.get(cookie_setting) if cookie_setting else None

        # Download into a private staging directory. Incomplete files never appear
        # inside a publication folder and the final name is assigned only on success.
        with tempfile.TemporaryDirectory(prefix=".socialvault-", dir=base_destination) as temp:
            staging = Path(temp)
            opts = {
                "format": self._format(),
                "outtmpl": str(staging / "%(title).150B [%(id)s].%(ext)s"),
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

            candidates = self._media_candidates(staging, post_id)
            if prepared.is_file() and prepared.suffix.lower() not in self.MEDIA_EXCLUDED:
                if prepared not in candidates:
                    candidates.insert(0, prepared)
            if not candidates:
                raise RuntimeError("yt-dlp terminó sin producir un archivo multimedia verificable.")

            # Prefer the largest final media file if the extractor leaves auxiliary
            # formats in staging; intermediate .part/.ytdl files are excluded.
            source = max(candidates, key=lambda path: path.stat().st_size)
            if source.stat().st_size <= 0:
                raise RuntimeError("El archivo descargado está vacío.")

            final_title = normalize_title((info or {}).get("title") or title) or post_id
            publication_dir = self._publication_folder(base_destination, final_title, post_id)
            publication_dir.mkdir(parents=True, exist_ok=True)
            target = self._named_path(publication_dir, final_title, post_id, source.suffix)

            digest = sha256_file(source)
            if target.exists():
                if target.is_file() and sha256_file(target) == digest:
                    return {
                        "path": str(target),
                        "size_bytes": target.stat().st_size,
                        "sha256": digest,
                        "info": info,
                    }
                # Never overwrite different bytes belonging to an earlier file.
                stem, suffix = target.stem, target.suffix
                number = 2
                while target.exists():
                    target = publication_dir / f"{stem} ({number}){suffix}"
                    number += 1

            shutil.move(str(source), str(target))
            if not target.is_file() or target.stat().st_size <= 0:
                raise RuntimeError("El archivo final no superó la comprobación de existencia y tamaño.")

            final_digest = sha256_file(target)
            return {
                "path": str(target),
                "size_bytes": target.stat().st_size,
                "sha256": final_digest,
                "info": info,
            }
