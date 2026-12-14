import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Post, QueueTask
from socialvault.core.queue_manager import QueueManager


def test_recover_interrupted_download_updates_task_and_publication(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'queue.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        creator = Creator(name="creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.flush()
        post = Post(platform="youtube", channel_id=channel.id, original_id="post1", status="DOWNLOADING")
        session.add(post)
        session.flush()
        task = QueueTask(post_id=post.id, status="DOWNLOADING", attempts=1)
        session.add(task)
        session.commit()

        recovered = QueueManager(session).recover()

        assert recovered == 1
        assert task.status == "QUEUED"
        assert post.status == "QUEUED"
        assert "interrumpida" in task.error
