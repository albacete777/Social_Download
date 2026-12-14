from sqlalchemy import func, select
from ..database.models import Creator, Channel, Post, QueueTask


def collect_stats(session):
    downloaded = session.scalar(
        select(func.count()).select_from(Post).where(Post.status == "DOWNLOADED")
    ) or 0
    failed = session.scalar(
        select(func.count()).select_from(Post).where(Post.status == "FAILED")
    ) or 0
    queued = session.scalar(
        select(func.count()).select_from(QueueTask).where(QueueTask.status == "QUEUED")
    ) or 0
    retry_wait = session.scalar(
        select(func.count()).select_from(QueueTask).where(QueueTask.status == "RETRY_WAIT")
    ) or 0
    paused = session.scalar(
        select(func.count()).select_from(QueueTask).where(QueueTask.status == "PAUSED")
    ) or 0
    return {
        "creators": session.scalar(select(func.count()).select_from(Creator)) or 0,
        "channels": session.scalar(select(func.count()).select_from(Channel)) or 0,
        "posts": session.scalar(select(func.count()).select_from(Post)) or 0,
        "downloaded": downloaded,
        "failed": failed,
        "queued": queued,
        "retry_wait": retry_wait,
        "paused": paused,
        "pending": queued + retry_wait + paused,
    }


def format_updates_report(stats):
    pending = stats.get("pending", stats.get("queued", 0))
    return (
        "**SocialVault — Actualizaciones de la biblioteca**\n"
        f"📥 Pendientes totales: **{pending}**\n"
        f"   • En cola: {stats.get('queued', 0)}\n"
        f"   • Esperando reintento: {stats.get('retry_wait', 0)}\n"
        f"   • Pausados: {stats.get('paused', 0)}\n"
        f"✅ Descargados: **{stats.get('downloaded', 0)}**\n"
        f"❌ Errores definitivos: **{stats.get('failed', 0)}**\n"
        f"📚 Publicaciones registradas: **{stats.get('posts', 0)}**"
    )
