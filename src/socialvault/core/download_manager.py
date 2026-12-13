from pathlib import Path
from sqlalchemy import select
from ..database.models import QueueTask, Post, Download
from ..services.ytdlp_downloader import YtDlpDownloader
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory
from ..services.metadata import write_metadata
from ..utils.validators import safe_filename

class DownloadManager:
    def __init__(self, session, settings, logger, notifier=None):
        self.session, self.settings, self.logger, self.notifier = session, settings, logger, notifier

    def process_one(self):
        task = self.session.scalar(select(QueueTask).where(QueueTask.status == "QUEUED").order_by(QueueTask.id))
        if not task:
            return False
        post = self.session.get(Post, task.post_id)
        channel = post  # channel lookup is explicit below to keep ORM state simple
        from ..database.models import Channel
        ch = self.session.get(Channel, post.channel_id)
        creator = ch.creator
        history = HistoryLogger(creator_directory(creator.name))
        task.status, post.status = "DOWNLOADING", "DOWNLOADING"
        task.attempts += 1
        self.session.commit()
        history.log("DOWNLOAD", f"Iniciando descarga: {post.title or post.original_id}",
                    f"Plataforma: {post.platform} | ID: {post.original_id} | URL: {post.url}")
        try:
            destination = creator_directory(creator.name) / post.platform / "videos"
            result = YtDlpDownloader(self.settings).download(post.url, destination, post.original_id)
            metadata_path = Path(result["path"]).with_suffix(".json")
            write_metadata(metadata_path, {"id": post.original_id, "title": post.title, "description": post.description,
                         "webpage_url": post.url, "upload_date": post.published_at, "duration": post.duration},
                         creator.name, ch.url, post.platform, result)
            post.status, task.status = "DOWNLOADED", "DONE"
            self.session.add(Download(post_id=post.id, path=result["path"], sha256=result["sha256"],
                                      size_bytes=result["size_bytes"], status="DOWNLOADED"))
            self.session.commit()
            history.log("SUCCESS", f"Descarga completada: {post.title or post.original_id}",
                        f"Ruta: {result['path']} | Tamaño: {result['size_bytes']} bytes")
            if self.notifier:
                self.notifier.send(f"SocialVault: descarga completada — {creator.name} / {post.title or post.original_id}\\n{post.url}")
        except Exception as exc:
            self.session.rollback()
            task = self.session.get(QueueTask, task.id)
            post = self.session.get(Post, post.id)
            task.status, task.error = ("FAILED" if task.attempts >= self.settings["max_retries"] else "QUEUED"), str(exc)
            post.status = "FAILED" if task.status == "FAILED" else "QUEUED"
            self.session.commit()
            history.log("ERROR", f"Error descargando {post.original_id}", str(exc))
            self.logger.exception("Descarga fallida: %s", post.original_id)
        return True
