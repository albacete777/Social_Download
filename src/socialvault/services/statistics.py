from sqlalchemy import func, select
from ..database.models import Creator, Channel, Post, QueueTask, Download

def collect_stats(session):
    return {
        "creators": session.scalar(select(func.count()).select_from(Creator)) or 0,
        "channels": session.scalar(select(func.count()).select_from(Channel)) or 0,
        "posts": session.scalar(select(func.count()).select_from(Post)) or 0,
        "downloaded": session.scalar(select(func.count()).select_from(Post).where(Post.status == "DOWNLOADED")) or 0,
        "failed": session.scalar(select(func.count()).select_from(Post).where(Post.status == "FAILED")) or 0,
        "queued": session.scalar(select(func.count()).select_from(QueueTask).where(QueueTask.status == "QUEUED")) or 0,
    }
