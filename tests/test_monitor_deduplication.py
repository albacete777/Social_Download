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


def test_same_platform_publication_is_queued_only_once_across_channels(tmp_path, monkeypatch):
    db = Database(f"sqlite:///{tmp_path/'monitor.sqlite3'}")
    db.initialize()
    monkeypatch.setitem(monitor_module.ADAPTERS, "youtube", FakeAdapter)
    monkeypatch.setattr(monitor_module, "creator_directory", lambda name: tmp_path / name)
    with db.Session() as session:
        first = Creator(name="creator-one")
        second = Creator(name="creator-two")
        session.add_all([first, second])
        session.flush()
        channel_one = Channel(creator_id=first.id, platform="youtube", url="https://youtube.com/@one")
        channel_two = Channel(creator_id=second.id, platform="youtube", url="https://youtube.com/@two")
        session.add_all([channel_one, channel_two])
        session.commit()

        monitor = monitor_module.Monitor(session, Logger(), {})
        monitor.check_channel(channel_one)
        monitor.check_channel(channel_two)

        assert len(list(session.scalars(select(Post)))) == 1
        assert len(list(session.scalars(select(QueueTask)))) == 1
