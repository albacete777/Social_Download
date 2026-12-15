from sqlalchemy import select
from ..database.models import QueueTask, Post


class QueueManager:
    def __init__(self, session):
        self.session = session

    def enqueue(self, post: Post):
        existing = self.session.scalar(select(QueueTask).where(QueueTask.post_id == post.id))
        if existing:
            return existing
        task = QueueTask(post_id=post.id)
        post.status = "QUEUED"
        self.session.add(task)
        self.session.flush()
        return task

    def recover(self):
        """Return interrupted downloads to the queue and keep both records consistent."""
        interrupted = list(self.session.scalars(
            select(QueueTask).where(QueueTask.status == "DOWNLOADING")
        ))
        for task in interrupted:
            task.status = "QUEUED"
            task.next_retry_at = None
            previous_error = task.error
            task.error = "Descarga interrumpida por el cierre del servicio; se reintentará."
            if previous_error:
                task.error += f" Error anterior: {previous_error[:300]}"
            post = self.session.get(Post, task.post_id)
            if post is not None and post.status == "DOWNLOADING":
                post.status = "QUEUED"
        self.session.commit()
        return len(interrupted)
