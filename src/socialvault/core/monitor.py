from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ..database.models import Channel, Post, Event
from ..platforms.youtube import YouTubeAdapter
from ..platforms.instagram import InstagramAdapter
from ..platforms.tiktok import TikTokAdapter
from ..services.history_logger import HistoryLogger
from ..services.file_manager import creator_directory
from .queue_manager import QueueManager

ADAPTERS = {"youtube": YouTubeAdapter, "instagram": InstagramAdapter, "tiktok": TikTokAdapter}

class Monitor:
    def __init__(self, session, logger):
        self.session, self.logger = session, logger

    def check_all(self):
        channels = list(self.session.scalars(select(Channel).where(Channel.active.is_(True))))
        for channel in channels:
            try:
                self.check_channel(channel)
            except Exception:
                self.logger.exception("Fallo monitorizando canal %s", channel.url)
                self.session.rollback()

    def check_channel(self, channel):
        adapter = ADAPTERS[channel.platform]()
        posts = adapter.list_posts(channel.url)
        creator = channel.creator
        history = HistoryLogger(creator_directory(creator.name))
        queue = QueueManager(self.session)
        added = 0
        for item in posts:
            original_id = str(item.get("id") or item.get("url") or "")
            if not original_id:
                continue
            post = self.session.scalar(select(Post).where(
                Post.platform == channel.platform, Post.channel_id == channel.id, Post.original_id == original_id))
            if post:
                continue
            post = Post(platform=channel.platform, channel_id=channel.id, original_id=original_id,
                        title=item.get("title"), url=item.get("webpage_url") or item.get("url"),
                        description=item.get("description"), published_at=item.get("upload_date"),
                        duration=item.get("duration"), status="DISCOVERED")
            self.session.add(post)
            self.session.flush()
            queue.enqueue(post)
            history.log("DETECTION", f"Nueva publicación detectada: {post.title or original_id}",
                        f"Plataforma: {channel.platform} | ID: {original_id} | URL: {post.url}")
            added += 1
        channel.last_checked_at = datetime.now(timezone.utc)
        self.session.commit()
        history.log("MONITOR", f"Comprobación completada: {channel.url}", f"Nuevas publicaciones: {added}")
        return added
