from datetime import datetime, timezone
from sqlalchemy import select
from ..database.models import Channel, Post
from ..platforms.youtube import YouTubeAdapter
from ..platforms.instagram import InstagramAdapter
from ..platforms.tiktok import TikTokAdapter
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory
from ..utils.validators import normalize_title
from .queue_manager import QueueManager

ADAPTERS = {"youtube": YouTubeAdapter, "instagram": InstagramAdapter, "tiktok": TikTokAdapter}


class Monitor:
    def __init__(self, session, logger, settings=None):
        self.session, self.logger = session, logger
        self.settings = settings or {}

    def check_all(self, force=False):
        channels = list(
            self.session.scalars(select(Channel).where(Channel.active.is_(True)))
        )
        total = 0
        now = datetime.now(timezone.utc)
        min_interval = int(self.settings.get("minimum_channel_check_interval_seconds", 900))
        for channel in channels:
            last_checked = channel.last_checked_at
            if not force and last_checked:
                if last_checked.tzinfo is None:
                    last_checked = last_checked.replace(tzinfo=timezone.utc)
                if (now - last_checked).total_seconds() < min_interval:
                    continue
            try:
                total += self.check_channel(channel)
            except Exception:
                self.logger.exception("Fallo monitorizando canal %s", channel.url)
                self.session.rollback()
        self.logger.info(
            "Comprobación terminada: %s canales revisados, %s publicaciones nuevas.",
            len(channels), total,
        )
        return total

    def check_channel(self, channel):
        adapter_class = ADAPTERS.get(channel.platform)
        if adapter_class is None:
            raise ValueError(f"Plataforma no admitida: {channel.platform}")
        posts = adapter_class(self.settings).list_posts(channel.url)
        creator = channel.creator
        history = HistoryLogger(creator_directory(creator.name))
        queue = QueueManager(self.session)
        added = 0
        # Consulta en bloque para evitar una consulta SQL por cada publicación.
        existing_ids = set(self.session.scalars(select(Post.original_id).where(
            Post.platform == channel.platform, Post.channel_id == channel.id)))

        for item in posts:
            original_id = str(item.get("id") or item.get("url") or "")
            url = item.get("webpage_url") or item.get("url")
            if not original_id or not url:
                continue

            if original_id in existing_ids:
                # Si el mismo vídeo aparece en la pestaña Shorts, conserva la
                # URL /shorts/ para clasificarlo correctamente al descargar/migrar.
                if channel.platform == "youtube" and "/shorts/" in str(url):
                    existing_post = self.session.scalar(select(Post).where(
                        Post.platform == channel.platform,
                        Post.channel_id == channel.id,
                        Post.original_id == original_id,
                    ))
                    if existing_post and "/shorts/" not in str(existing_post.url or ""):
                        existing_post.url = url
                continue

            post = Post(
                platform=channel.platform,
                channel_id=channel.id,
                original_id=original_id,
                title=normalize_title(item.get("title")),
                url=url,
                description=item.get("description"),
                published_at=item.get("upload_date"),
                duration=item.get("duration"),
                status="DISCOVERED",
            )
            self.session.add(post)
            self.session.flush()
            queue.enqueue(post)
            existing_ids.add(original_id)
            history.log(
                "DETECTION",
                f"Nueva publicación detectada: {post.title or original_id}",
                f"Plataforma: {channel.platform} | ID: {original_id} | URL: {post.url}",
            )
            added += 1

        channel.last_checked_at = datetime.now(timezone.utc)
        self.session.commit()
        history.log(
            "MONITOR",
            f"Comprobación completada: {channel.url}",
            f"Publicaciones devueltas por yt-dlp: {len(posts)} | Nuevas en cola: {added}",
        )
        self.logger.info(
            "%s (%s): yt-dlp devolvió %s publicaciones; %s nuevas.",
            creator.name, channel.platform, len(posts), added,
        )
        return added
