from pathlib import Path
import logging
import shutil

from yt_dlp import YoutubeDL

from ..utils.validators import safe_filename, normalize_title
from ..utils.helpers import sha256_file
from .storage_guard import StorageGuard, storage_mount_error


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
    MEDIA_EXTENSIONS = {
        ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi",
        ".mp3", ".m4a", ".opus", ".wav", ".jpg", ".jpeg", ".png", ".webp", ".gif",
    }

    def __init__(self, settings: dict, progress_callback=None):
        self.settings = settings
        self.progress_callback = progress_callback
        self.storage_guard = StorageGuard(settings)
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
        # Each download has an isolated staging directory. Playlist/carousel entries
        # can have child IDs unrelated to the parent publication ID, so do not
        # discard valid media based on a filename-ID substring.
        return sorted(
            (
                path for path in staging.rglob("*")
                if path.is_file()
                and not path.is_symlink()
                and path.suffix.lower() in self.MEDIA_EXTENSIONS
                and path.suffix.lower() not in self.MEDIA_EXCLUDED
                and path.stat().st_size > 0
            ),
            key=lambda path: (path.name.casefold(), str(path)),
        )

    @staticmethod
    def _collision_free_path(directory: Path, filename: str, digest: str) -> tuple[Path, bool]:
        target = directory / filename
        if target.is_file():
            try:
                if sha256_file(target) == digest:
                    return target, True
            except OSError:
                pass
        if not target.exists():
            return target, False
        stem, suffix = target.stem, target.suffix
        number = 2
        while True:
            candidate = directory / f"{stem} ({number}){suffix}"
            if not candidate.exists():
                return candidate, False
            if candidate.is_file():
                try:
                    if sha256_file(candidate) == digest:
                        return candidate, True
                except OSError:
                    pass
            number += 1

    @staticmethod
    def _staging_directory(destination: Path, post_id: str) -> Path:
        import hashlib
        identity = hashlib.sha256(str(post_id).encode("utf-8")).hexdigest()[:20]
        return destination / f".socialvault-staging-{identity}"

    @classmethod
    def cleanup_staging(cls, destination: str | Path, post_id: str, settings: dict | None = None) -> bool:
        folder = Path(destination).expanduser()
        if settings:
            reason = storage_mount_error(folder, settings)
            if reason:
                return False
        staging = cls._staging_directory(folder, post_id)
        if not staging.exists():
            return True
        try:
            shutil.rmtree(staging)
            return True
        except OSError:
            return False

    def download(
        self,
        url: str,
        destination: str | Path,
        post_id: str,
        title: str | None = None,
        platform: str | None = None,
    ) -> dict:
        base_destination = Path(destination).expanduser()

        def assert_storage_available():
            reason = storage_mount_error(base_destination, self.settings)
            if reason:
                raise RuntimeError(reason)

        assert_storage_available()
        base_destination.mkdir(parents=True, exist_ok=True)
        staging = self._staging_directory(base_destination, post_id)
        if staging.is_symlink():
            raise RuntimeError("La carpeta temporal de descarga no puede ser un enlace simbólico.")
        staging.mkdir(parents=True, exist_ok=True)
        try:
            staging.resolve().relative_to(base_destination.resolve())
        except ValueError as exc:
            raise RuntimeError("La carpeta temporal de descarga está fuera de la biblioteca.") from exc

        # Recover files that were fully downloaded and moved into the publication
        # staging subfolder just before an earlier process interruption.
        pending_publication = staging / "publication"
        if pending_publication.is_symlink():
            raise RuntimeError("La carpeta temporal de publicación no puede ser un enlace simbólico.")
        if pending_publication.is_dir():
            for pending_file in list(pending_publication.iterdir()):
                if not pending_file.is_file():
                    continue
                recovered = staging / pending_file.name
                if recovered.exists():
                    try:
                        if sha256_file(recovered) == sha256_file(pending_file):
                            pending_file.unlink()
                            continue
                    except OSError:
                        pass
                    stem, suffix = recovered.stem, recovered.suffix
                    number = 2
                    while recovered.exists():
                        recovered = staging / f"{stem}.recovered-{number}{suffix}"
                        number += 1
                shutil.move(str(pending_file), str(recovered))
            shutil.rmtree(pending_publication, ignore_errors=True)

        def hook(data):
            assert_storage_available()
            storage = self.storage_guard.check(base_destination)
            if not storage.allowed:
                raise RuntimeError(storage.reason or "Se ha alcanzado un límite de almacenamiento.")
            if self.progress_callback:
                self.progress_callback(data)

        cookie_setting = {
            "youtube": "youtube_cookies_file",
            "instagram": "instagram_cookies_file",
        }.get(platform)
        cookie_file = self.settings.get(cookie_setting) if cookie_setting else None
        # Extra yt-dlp settings may tune extractors, but cannot override the
        # private staging path, resume behavior, safety hooks or output policy.
        opts = dict(self.settings.get("ytdlp_options", {}))
        opts.update({
            "format": self._format(),
            "outtmpl": str(staging / "%(title).150B [%(id)s].%(ext)s"),
            # Instagram posts may be carousels; preserve every media entry.
            # Other sources are always queued as individual publications.
            "noplaylist": platform != "instagram",
            "continuedl": True,
            "overwrites": False,
            "retries": int(self.settings.get("max_retries", 3)),
            "fragment_retries": int(self.settings.get("max_retries", 3)),
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": False,
            "merge_output_format": self.settings.get("preferred_format", "mp4"),
            "ffmpeg_location": self.settings.get("ffmpeg_location"),
        })
        if cookie_file:
            cookie_path = Path(cookie_file).expanduser()
            if not cookie_path.is_file():
                raise FileNotFoundError(f"No existe el archivo de cookies configurado: {cookie_path}")
            opts["cookiefile"] = str(cookie_path.resolve())
        try:
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                prepared = Path(ydl.prepare_filename(info)) if info else None
        except Exception as exc:
            if _is_rate_limit_error(exc):
                raise DownloadRateLimitError(
                    "La plataforma ha aplicado un límite temporal (HTTP 429/throttling). "
                    "SocialVault ha pausado esta tarea; no cambiará la IP ni intentará "
                    "eludir el límite. Espera antes de reanudar las descargas."
                ) from exc
            # Keep the private staging directory so yt-dlp can resume .part files.
            raise

        assert_storage_available()
        final_storage_check = self.storage_guard.check(base_destination, force=True)
        if not final_storage_check.allowed:
            raise RuntimeError(final_storage_check.reason or "Se ha alcanzado un límite de almacenamiento.")
        candidates = self._media_candidates(staging, post_id)
        if prepared and prepared.is_file() and prepared.suffix.lower() in self.MEDIA_EXTENSIONS:
            if prepared not in candidates and prepared.stat().st_size > 0:
                candidates.insert(0, prepared)
        if not candidates:
            raise RuntimeError("yt-dlp terminó sin producir archivos multimedia verificables.")

        entries = info.get("entries") if isinstance(info, dict) else None
        is_multi_media = bool(
            isinstance(info, dict)
            and (
                info.get("_type") in {"multi_video", "playlist"}
                or (isinstance(entries, (list, tuple)) and len(entries) > 1)
            )
        )
        if is_multi_media and isinstance(entries, (list, tuple)) and len(candidates) < len(entries):
            raise RuntimeError(
                f"Publicación multimedia incompleta: el extractor anunció {len(entries)} elementos "
                f"y solo se encontraron {len(candidates)} archivos válidos."
            )
        if not is_multi_media and len(candidates) > 1:
            candidates = [max(candidates, key=lambda path: path.stat().st_size)]
        elif is_multi_media and isinstance(entries, (list, tuple)):
            entry_ids = [
                str(entry.get("id")) for entry in entries
                if isinstance(entry, dict) and entry.get("id")
            ]
            if entry_ids:
                def playlist_order(path):
                    for index, entry_id in enumerate(entry_ids):
                        if entry_id in path.name:
                            return index
                    return len(entry_ids)
                candidates.sort(key=playlist_order)

        final_title = normalize_title((info or {}).get("title") or title) or post_id
        publication_dir = self._publication_folder(base_destination, final_title, post_id)
        staged_publication = staging / "publication"
        if staged_publication.is_symlink():
            raise RuntimeError("La carpeta temporal de publicación no puede ser un enlace simbólico.")
        staged_publication.mkdir(exist_ok=True)
        staged_files = []

        for index, source in enumerate(candidates, start=1):
            if not source.is_file() or source.stat().st_size <= 0:
                continue
            staged_target = self._named_path(staged_publication, final_title, post_id, source.suffix)
            if is_multi_media:
                staged_target = staged_target.with_name(
                    f"{staged_target.stem} ({index:02d}){staged_target.suffix}"
                )
            if source.resolve() != staged_target.resolve():
                shutil.move(str(source), str(staged_target))
            if not staged_target.is_file() or staged_target.stat().st_size <= 0:
                raise RuntimeError("Un archivo multimedia no superó la validación en staging.")
            digest = sha256_file(staged_target)
            if sha256_file(staged_target) != digest:
                raise RuntimeError("Falló la verificación SHA-256 de un archivo multimedia.")
            staged_files.append((staged_target, digest, staged_target.stat().st_size))

        if not staged_files:
            raise RuntimeError("No quedó ningún archivo multimedia final válido.")

        assert_storage_available()
        final_files = []
        if publication_dir.is_symlink():
            raise RuntimeError("La carpeta final de publicación no puede ser un enlace simbólico.")
        if not publication_dir.exists():
            # Atomic directory publication: the visible folder appears only after
            # all media items have been staged and verified.
            staged_publication.replace(publication_dir)
            for staged_target, digest, size in staged_files:
                target = publication_dir / staged_target.name
                final_files.append({
                    "path": str(target), "size_bytes": size, "sha256": digest,
                })
        else:
            if not publication_dir.is_dir():
                raise RuntimeError(f"La ruta de publicación existe y no es una carpeta: {publication_dir}")
            for staged_target, digest, _size in staged_files:
                target, identical = self._collision_free_path(
                    publication_dir, staged_target.name, digest
                )
                if identical:
                    staged_target.unlink()
                else:
                    shutil.move(str(staged_target), str(target))
                if not target.is_file() or sha256_file(target) != digest:
                    raise RuntimeError("Un archivo publicado no superó la verificación SHA-256.")
                final_files.append({
                    "path": str(target), "size_bytes": target.stat().st_size, "sha256": digest,
                })

        if not final_files:
            raise RuntimeError("No quedó ningún archivo multimedia final válido.")

        primary = final_files[0]
        result = {
            "path": primary["path"],
            "size_bytes": primary["size_bytes"],
            "sha256": primary["sha256"],
            "files": final_files,
            "info": info,
        }
        # The complete publication is now safely in its final folder. Only
        # clean the private staging directory while the external volume is still mounted.
        if not storage_mount_error(base_destination, self.settings):
            shutil.rmtree(staging, ignore_errors=True)
        return result
