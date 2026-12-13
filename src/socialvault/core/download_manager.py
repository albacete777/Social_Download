from pathlib import Path
from sqlalchemy import select
from ..database.models import QueueTask, Post, Download
from ..services.ytdlp_downloader import YtDlpDownloader, DownloadRateLimitError
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory, download_directory
from ..services.metadata import write_metadata
from ..services.instagram_archive import save_instagram_archive
from ..services.rate_limit_guard import RateLimitGuard
from ..utils.validators import normalize_title


class DownloadManager:
    def __init__(self, session, settings, logger, notifier=None):
        self.session, self.settings, self.logger, self.notifier = session, settings, logger, notifier
        self.rate_guard = RateLimitGuard(backoff=settings.get("rate_limit_backoff_seconds"))

    def process_one(self):
        if self.rate_guard.remaining():
            return False
        # Cuando vence el backoff, reencola automáticamente las tareas pausadas.
        paused = list(self.session.scalars(select(QueueTask).where(QueueTask.status == "PAUSED")))
        for item in paused:
            paused_post = self.session.get(Post, item.post_id)
            if paused_post and paused_post.status == "PAUSED":
                item.status, paused_post.status = "QUEUED", "QUEUED"
        if paused:
            self.session.commit()
        task = self.session.scalar(
            select(QueueTask)
            .where(QueueTask.status == "QUEUED")
            .order_by(QueueTask.id)
        )
        if not task:
            return False

        task_id = task.id
        post_id = task.post_id
        post = self.session.get(Post, post_id)
        if post is None:
            task.status = "FAILED"
            task.error = "La publicación asociada ya no existe."
            self.session.commit()
            self.logger.error("Tarea %s sin publicación asociada.", task_id)
            return True

        from ..database.models import Channel
        ch = self.session.get(Channel, post.channel_id)
        if ch is None:
            task.status = "FAILED"
            task.error = "El canal asociado ya no existe."
            self.session.commit()
            self.logger.error("Tarea %s sin canal asociado.", task_id)
            return True

        creator = ch.creator
        history = HistoryLogger(creator_directory(creator.name))
        task.status, post.status = "DOWNLOADING", "DOWNLOADING"
        task.attempts += 1
        self.session.commit()
        history.log(
            "DOWNLOAD",
            f"Iniciando descarga: {post.title or post.original_id}",
            f"Plataforma: {post.platform} | ID: {post.original_id} | URL: {post.url}",
        )

        try:
            root = self.settings.get("download_dir", "downloads")
            destination = download_directory(root, creator.name, post.platform)
            result = YtDlpDownloader(self.settings).download(
                post.url, destination, post.original_id, title=post.title, platform=post.platform
            )
            self.rate_guard.reset()
            info = result.get("info") or {}
            post.title = normalize_title(post.title or info.get("title"))
            post.description = post.description or info.get("description")
            metadata_path = Path(result["path"]).with_suffix(".json")
            write_metadata(
                metadata_path,
                {
                    "id": post.original_id,
                    "title": post.title,
                    "description": post.description,
                    "webpage_url": post.url,
                    "upload_date": post.published_at,
                    "duration": post.duration,
                },
                creator.name,
                ch.url,
                post.platform,
                result,
            )
            if post.platform == "instagram":
                save_instagram_archive(
                    Path(result["path"]).parent,
                    {
                        "id": post.original_id,
                        "title": post.title,
                        "description": post.description,
                        "webpage_url": post.url,
                    },
                    result,
                )

            post.status, task.status = "DOWNLOADED", "DONE"
            self.session.add(
                Download(
                    post_id=post.id,
                    path=result["path"],
                    sha256=result["sha256"],
                    size_bytes=result["size_bytes"],
                    status="DOWNLOADED",
                )
            )
            self.session.commit()
            history.log(
                "SUCCESS",
                f"Descarga completada: {post.title or post.original_id}",
                f"Ruta: {result['path']} | Tamaño: {result['size_bytes']} bytes",
            )

            if self.notifier:
                sent = self.notifier.send(
                    f"**SocialVault — descarga completada**\n"
                    f"Creador: {creator.name}\n"
                    f"Plataforma: {post.platform}\n"
                    f"Publicación: {post.title or post.original_id}\n"
                    f"Archivo: {result['path']}\n"
                    f"Enlace: {post.url}"
                , category="downloads")
                if not sent:
                    self.logger.warning(
                        "Descarga correcta, pero no se pudo notificar a Discord: %s",
                        post.original_id,
                    )
        except DownloadRateLimitError as exc:
            self.session.rollback()
            delay = self.rate_guard.register()
            task = self.session.get(QueueTask, task_id)
            post = self.session.get(Post, post_id)
            task.status = "PAUSED"
            task.error = str(exc)
            post.status = "PAUSED"
            self.session.commit()
            history.log("ERROR", f"Descarga pausada por límite de la plataforma: {post.original_id}", str(exc))
            self.logger.warning("Descarga pausada por rate limit: %s", post.original_id)
            if self.notifier:
                self.notifier.send(
                    f"**SocialVault — cola pausada por límite**\n"
                    f"Plataforma: {post.platform}\n"
                    f"Creador: {creator.name}\n"
                    f"Publicación: {post.title or post.original_id}\n"
                    f"Motivo: {str(exc)[:900]}\n"
                    f"Espera aplicada: {delay // 60} minutos. La cola se reanudará automáticamente.", category="alerts"
                )
        except Exception as exc:
            self.session.rollback()
            task = self.session.get(QueueTask, task_id)
            post = self.session.get(Post, post_id)
            task.status = (
                "FAILED"
                if task.attempts >= int(self.settings.get("max_retries", 3))
                else "QUEUED"
            )
            task.error = str(exc)
            post.status = "FAILED" if task.status == "FAILED" else "QUEUED"
            self.session.commit()
            history.log("ERROR", f"Error descargando {post.original_id}", str(exc))
            self.logger.exception("Descarga fallida: %s", post.original_id)
            if self.notifier:
                self.notifier.send(f"**SocialVault — error de descarga**\n{post.title or post.original_id}\n{str(exc)[:1000]}", category="alerts")
        return True
