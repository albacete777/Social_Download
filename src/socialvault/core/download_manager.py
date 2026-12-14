from pathlib import Path
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from ..database.models import QueueTask, Post, Download
from ..services.runtime_state import get_runtime_value, set_runtime_value
from ..services.ytdlp_downloader import YtDlpDownloader, DownloadRateLimitError
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory, download_directory
from ..services.metadata import write_metadata
from ..services.instagram_archive import save_instagram_archive
from ..services.thumbnail_generator import generate_thumbnail
from ..services.rate_limit_guard import RateLimitGuard
from ..services.storage_guard import StorageGuard, storage_mount_error
from ..services.duplicate_detector import reuse_identical_file
from ..services.content_classifier import classify_content_type
from ..utils.validators import normalize_title


def _retry_delay_seconds(attempt: int) -> int:
    """Backoff: 5 min, 15 min, then +15 min per failure up to 2 hours."""
    attempt = max(1, int(attempt))
    if attempt == 1:
        return 300
    if attempt == 2:
        return 900
    return min(1800 + (attempt - 3) * 900, 7200)


def _format_wait(seconds):
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours} h")
    if minutes:
        parts.append(f"{minutes} min")
    if secs and not hours:
        parts.append(f"{secs} s")
    return " ".join(parts) or "menos de 1 s"


class DownloadManager:
    def __init__(self, session, settings, logger, notifier=None, session_factory=None):
        self.session, self.settings, self.logger, self.notifier = session, settings, logger, notifier
        self.session_factory = session_factory
        self.rate_guard = RateLimitGuard(backoff=settings.get("rate_limit_backoff_seconds"))
        self.storage_guard = StorageGuard(settings)
        self._storage_warning_active = False

    def process_one(self):
        if get_runtime_value(self.session, "queue_mode", "running") != "running":
            return False
        if self.rate_guard.remaining():
            return False
        now = datetime.now(timezone.utc)
        retry_tasks = list(self.session.scalars(select(QueueTask).where(QueueTask.status == "RETRY_WAIT")))
        reactivated = False
        for item in retry_tasks:
            retry_at = item.next_retry_at
            if retry_at is None:
                item.status = "QUEUED"
                reactivated = True
            else:
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                if retry_at <= now:
                    item.status = "QUEUED"
                    item.next_retry_at = None
                    reactivated = True
        if reactivated:
            self.session.commit()
        paused = list(self.session.scalars(select(QueueTask).where(QueueTask.status == "PAUSED")))
        for item in paused:
            paused_post = self.session.get(Post, item.post_id)
            if paused_post and paused_post.status == "PAUSED":
                item.status, paused_post.status = "QUEUED", "QUEUED"
        if paused:
            self.session.commit()
        task = self.session.scalar(select(QueueTask).where(QueueTask.status == "QUEUED").order_by(QueueTask.id))
        if not task:
            return False

        task_id, post_id = task.id, task.post_id
        post = self.session.get(Post, post_id)
        if post is None:
            task.status, task.error = "FAILED", "La publicación asociada ya no existe."
            self.session.commit()
            self.logger.error("Tarea %s sin publicación asociada.", task_id)
            return True

        from ..database.models import Channel
        ch = self.session.get(Channel, post.channel_id)
        if ch is None:
            task.status, task.error = "FAILED", "El canal asociado ya no existe."
            self.session.commit()
            self.logger.error("Tarea %s sin canal asociado.", task_id)
            return True

        creator = ch.creator
        history = HistoryLogger(creator_directory(creator.name), self.session_factory, actor_name=creator.name)
        root = self.settings.get("download_dir", "downloads")
        storage = self.storage_guard.check(root)
        if storage.warning:
            self.logger.warning(
                "Almacenamiento cercano al límite: %.2f GB usados.",
                storage.used_bytes / (1024 ** 3),
            )
            if self.notifier and not self._storage_warning_active:
                self.notifier.send(
                    f"**SocialVault — almacenamiento cercano al límite**\n"
                    f"Uso de biblioteca: {storage.used_bytes / (1024 ** 3):.2f} GB. "
                    "Se pausarán las nuevas descargas al alcanzar el límite.",
                    category="alerts",
                )
            self._storage_warning_active = True
        else:
            self._storage_warning_active = False
        if not storage.allowed:
            self.logger.error("Cola pausada por almacenamiento: %s", storage.reason)
            set_runtime_value(self.session, "queue_mode", "paused")
            if self.notifier:
                self.notifier.send(
                    f"**SocialVault — cola pausada por almacenamiento**\n{storage.reason}\n"
                    "Libera espacio o conecta el disco y pulsa Encender para continuar.",
                    category="alerts",
                )
            return False
        task.status, post.status = "DOWNLOADING", "DOWNLOADING"
        task.attempts += 1
        self.session.commit()
        history.log("DOWNLOAD", f"Iniciando descarga: {post.title or post.original_id}",
                    f"Plataforma: {post.platform} | Tipo: {post.content_type or 'pendiente de clasificar'} | ID: {post.original_id} | URL: {post.url}")

        destination = None
        try:
            mount_error = storage_mount_error(root, self.settings)
            if mount_error:
                raise RuntimeError(mount_error)
            content_type = post.content_type or classify_content_type(post.platform, post.url)
            destination = download_directory(root, creator.name, post.platform, content_type=content_type)
            result = YtDlpDownloader(self.settings).download(
                post.url, destination, post.original_id, title=post.title, platform=post.platform
            )
            self.rate_guard.reset()
            self.storage_guard.invalidate()
            info = result.get("info") or {}
            post.title = normalize_title(info.get("title") or post.title)
            post.description = post.description or info.get("description")
            media_files = result.get("files") or [{
                "path": result["path"], "size_bytes": result["size_bytes"], "sha256": result["sha256"],
            }]

            for media in media_files:
                mount_error = storage_mount_error(root, self.settings)
                if mount_error:
                    raise RuntimeError(mount_error)
                media_path = Path(media["path"])
                duplicate_source = reuse_identical_file(self.session, media_path, media["sha256"])
                if duplicate_source:
                    self.logger.info(
                        "Contenido duplicado detectado: %s comparte SHA-256 con %s.",
                        media_path, duplicate_source,
                    )
                downloaded_item = result | media
                write_metadata(
                    media_path.with_suffix(".json"),
                    {
                        "id": post.original_id, "title": post.title, "description": post.description,
                        "webpage_url": post.url, "upload_date": post.published_at, "duration": post.duration,
                        "content_type": content_type,
                    },
                    creator.name, ch.url, post.platform, downloaded_item,
                )
                self.session.add(Download(
                    post_id=post.id, path=str(media_path), sha256=media["sha256"],
                    size_bytes=media["size_bytes"], status="DOWNLOADED",
                ))

            mount_error = storage_mount_error(root, self.settings)
            if mount_error:
                raise RuntimeError(mount_error)
            generate_thumbnail(Path(result["path"]).parent, result["path"], self.settings.get("ffmpeg_location"))

            if post.platform == "instagram":
                mount_error = storage_mount_error(root, self.settings)
                if mount_error:
                    raise RuntimeError(mount_error)
                save_instagram_archive(Path(result["path"]).parent, {
                    "id": post.original_id, "title": post.title, "description": post.description,
                    "webpage_url": post.url, "content_type": content_type,
                }, result)

            post.status, task.status = "DOWNLOADED", "DONE"
            task.next_retry_at = None
            task.error = None
            self.session.commit()
            history.log("SUCCESS", f"Descarga completada: {post.title or post.original_id}",
                        f"Archivos: {len(media_files)} | Carpeta: {Path(result['path']).parent}")

            if self.notifier:
                sent = self.notifier.send(
                    f"**SocialVault — descarga completada**\nCreador: {creator.name}\nPlataforma: {post.platform}\n"
                    f"Publicación: {post.title or post.original_id}\nArchivos: {len(media_files)}\n"
                    f"Carpeta: {Path(result['path']).parent}\nEnlace: {post.url}",
                    category="downloads")
                if not sent:
                    self.logger.warning("Descarga correcta, pero no se pudo notificar a Discord: %s", post.original_id)
        except DownloadRateLimitError as exc:
            self.session.rollback()
            delay = self.rate_guard.register()
            task, post = self.session.get(QueueTask, task_id), self.session.get(Post, post_id)
            task.status, task.error = "PAUSED", str(exc)
            post.status = "PAUSED"
            self.session.commit()
            history.log("ERROR", f"Descarga pausada por límite de la plataforma: {post.original_id}", str(exc))
            self.logger.warning("Descarga pausada por rate limit: %s", post.original_id)
            if self.notifier:
                self.notifier.send(
                    f"**SocialVault — cola pausada por límite**\nPlataforma: {post.platform}\nCreador: {creator.name}\n"
                    f"Publicación: {post.title or post.original_id}\nMotivo: {str(exc)[:900]}\n"
                    f"Espera aplicada: {delay // 60} minutos. La cola se reanudará automáticamente.", category="alerts")
        except Exception as exc:
            self.session.rollback()
            task, post = self.session.get(QueueTask, task_id), self.session.get(Post, post_id)
            max_attempts = int(self.settings.get("download_retry_max_attempts", 0))
            will_retry = max_attempts == 0 or task.attempts < max_attempts
            delay = _retry_delay_seconds(task.attempts) if will_retry else 0
            retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay) if will_retry else None
            if not will_retry and destination is not None:
                YtDlpDownloader.cleanup_staging(destination, post.original_id, self.settings)
            task.status, task.next_retry_at, task.error = ("RETRY_WAIT" if will_retry else "FAILED"), retry_at, str(exc)
            post.status = "RETRY_WAIT" if will_retry else "FAILED"
            self.session.commit()
            if will_retry:
                wait_text = _format_wait(delay)
                retry_clock = retry_at.astimezone().strftime("%H:%M:%S")
                warning = (f"No se ha podido descargar la publicación «{post.title or post.original_id}» de {creator.name}. "
                           f"Intento {task.attempts}" + (f"/{max_attempts}" if max_attempts else "") +
                           f". Próximo reintento en {wait_text} (aprox. a las {retry_clock}).")
                history.log("ERROR", warning, str(exc))
                self.logger.warning("%s Motivo: %s", warning, str(exc))
            else:
                warning = (f"No se ha podido descargar la publicación «{post.title or post.original_id}» de {creator.name}. "
                           f"Se han agotado los {max_attempts} intentos; no quedan reintentos automáticos.")
                history.log("ERROR", warning, str(exc))
                self.logger.error("%s Motivo: %s", warning, str(exc))
            if self.notifier:
                notice = (f"**SocialVault — advertencia de descarga**\nCreador: {creator.name}\nPlataforma: {post.platform}\n"
                          f"Publicación: {post.title or post.original_id}\nEnlace: {post.url}\nMotivo: {str(exc)[:700]}\n")
                if will_retry:
                    notice += (f"**No se ha podido descargar.** Próximo reintento en {wait_text} "
                               f"(aprox. a las {retry_clock}). Intento {task.attempts}" +
                               (f"/{max_attempts}" if max_attempts else "") + ".")
                else:
                    notice += f"**No se ha podido descargar.** Se alcanzó el límite de {max_attempts} intentos; no habrá más reintentos automáticos."
                self.notifier.send(notice, category="alerts")
        return True
