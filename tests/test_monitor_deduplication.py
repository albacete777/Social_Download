import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from sqlalchemy import select
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Post, QueueTask
from socialvault.core import monitor as monitor_module


class FakeAdapter:
    def __init__(self, settings):
        pass

    def list_posts(self, url):
        return [{
            "id": "same-video-id",
            "webpage_url": "https://www.youtube.com/watch?v=same-video-id",
            "title": "Same video",
        }]


class Logger:
    def info(self, *args, **kwargs): pass
    def exception(self, *args, **kwargs): pass


def test_deduplicate_across_channels_but_not_across_creators(tmp_path, monkeypatch):
    db = Database(f"sqlite:///{tmp_path/'monitor.sqlite3'}")
    db.initialize()
    monkeypatch.setitem(monitor_module.ADAPTERS, "youtube", FakeAdapter)
    monkeypatch.setattr(monitor_module, "creator_directory", lambda name: tmp_path / name)
    with db.Session() as session:
        first_creator = Creator(name="creator-one")
        second_creator = Creator(name="creator-two")
        session.add_all([first_creator, second_creator])
        session.flush()
        channels = [
            Channel(creator_id=first_creator.id, platform="youtube", url="https://youtube.com/@one"),
            Channel(creator_id=first_creator.id, platform="youtube", url="https://youtube.com/@one-alt"),
            Channel(creator_id=second_creator.id, platform="youtube", url="https://youtube.com/@two"),
        ]
        session.add_all(channels)
        session.commit()

        monitor = monitor_module.Monitor(session, Logger(), {})
        for channel in channels:
            monitor.check_channel(channel)

        posts = list(session.scalars(select(Post).order_by(Post.id)))
        tasks = list(session.scalars(select(QueueTask).order_by(QueueTask.id)))
        assert len(posts) == 2
        assert len(tasks) == 2
        assert {post.channel_id for post in posts} == {channels[0].id, channels[2].id}
