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
        for task in self.session.scalars(select(QueueTask).where(QueueTask.status == "DOWNLOADING")):
            task.status = "QUEUED"
        self.session.commit()
