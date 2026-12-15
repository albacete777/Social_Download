from datetime import datetime, timezone
from sqlalchemy import select
from ..database.models import Channel, Post
from ..platforms.youtube import YouTubeAdapter
from ..platforms.instagram import InstagramAdapter
from ..platforms.tiktok import TikTokAdapter
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory
from ..services.content_classifier import classify_content_type
from ..utils.validators import normalize_title
from .queue_manager import QueueManager

ADAPTERS = {"youtube": YouTubeAdapter, "instagram": InstagramAdapter, "tiktok": TikTokAdapter}


class Monitor:
    def __init__(self, session, logger, settings=None, session_factory=None):
        self.session, self.logger = session, logger
        self.settings = settings or {}
        self.session_factory = session_factory

    def check_all(self, force=False):
        channels = list(self.session.scalars(select(Channel).where(Channel.active.is_(True))))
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
        self.logger.info("Comprobación terminada: %s canales revisados, %s publicaciones nuevas.", len(channels), total)
        return total

    def check_channel(self, channel):
        adapter_class = ADAPTERS.get(channel.platform)
        if adapter_class is None:
            raise ValueError(f"Plataforma no admitida: {channel.platform}")
        posts = adapter_class(self.settings).list_posts(channel.url)
        creator = channel.creator
        history = HistoryLogger(creator_directory(creator.name), self.session_factory, actor_name=creator.name)
        queue = QueueManager(self.session)
        added = 0
        history_events = []
        # Deduplicate across URLs belonging to the same creator, but never merge
        # two different creators that happen to expose the same platform ID.
        existing_ids = set(self.session.scalars(
            select(Post.original_id)
            .join(Channel, Channel.id == Post.channel_id)
            .where(Post.platform == channel.platform, Channel.creator_id == channel.creator_id)
        ))

        for item in posts:
            original_id = str(item.get("id") or item.get("url") or "")
            url = item.get("webpage_url") or item.get("url")
            if not original_id or not url:
                continue
            content_type = classify_content_type(channel.platform, url, item)
            if original_id in existing_ids:
                existing_post = self.session.scalar(
                    select(Post)
                    .join(Channel, Channel.id == Post.channel_id)
                    .where(
                        Post.platform == channel.platform,
                        Post.original_id == original_id,
                        Channel.creator_id == channel.creator_id,
                    )
                )
                if existing_post:
                    existing_post.content_type = content_type
                    if channel.platform == "youtube" and content_type == "shorts":
                        existing_post.url = url
                continue

            post = Post(
                platform=channel.platform,
                channel_id=channel.id,
                original_id=original_id,
                title=normalize_title(item.get("title")),
                url=url,
                content_type=content_type,
                description=item.get("description"),
                published_at=item.get("upload_date"),
                duration=item.get("duration"),
                status="DISCOVERED",
            )
            self.session.add(post)
            self.session.flush()
            queue.enqueue(post)
            existing_ids.add(original_id)
            history_events.append((
                "DETECTION",
                f"Nueva publicación detectada: {post.title or original_id}",
                f"Plataforma: {channel.platform} | Tipo: {content_type} | ID: {original_id} | URL: {post.url}",
            ))
            added += 1

        channel.last_checked_at = datetime.now(timezone.utc)
        self.session.commit()
        for category, message, details in history_events:
            history.log(category, message, details)
        history.log("MONITOR", f"Comprobación completada: {channel.url}",
                    f"Publicaciones devueltas por yt-dlp: {len(posts)} | Nuevas en cola: {added}")
        self.logger.info("%s (%s): yt-dlp devolvió %s publicaciones; %s nuevas.", creator.name, channel.platform, len(posts), added)
        return added
