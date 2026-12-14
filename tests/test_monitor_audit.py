import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from sqlalchemy import select
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, AuditLog
from socialvault.core import monitor as monitor_module


class FakeAdapter:
    def __init__(self, settings):
        pass

    def list_posts(self, url):
        return [{
            "id": "post123",
            "webpage_url": "https://www.youtube.com/watch?v=post123",
            "title": "New video",
        }]


class Logger:
    def info(self, *args, **kwargs): pass
    def exception(self, *args, **kwargs): pass


def test_monitor_events_are_written_to_global_activity_log(tmp_path, monkeypatch):
    db = Database(f"sqlite:///{tmp_path/'monitor-audit.sqlite3'}")
    db.initialize()
    monkeypatch.setitem(monitor_module.ADAPTERS, "youtube", FakeAdapter)
    monkeypatch.setattr(monitor_module, "creator_directory", lambda name: tmp_path / name)
    with db.Session() as session:
        creator = Creator(name="creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.commit()
        monitor = monitor_module.Monitor(session, Logger(), {}, session_factory=db.Session)
        monitor.check_channel(channel)

    with db.Session() as session:
        actions = set(session.scalars(select(AuditLog.action)))
        assert "history:detection" in actions
        assert "history:monitor" in actions
