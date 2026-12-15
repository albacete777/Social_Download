import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.database.database import Database
from socialvault.database.models import ApplicationSetting
from socialvault.services.runtime_state import (
    consume_system_action,
    get_runtime_value,
    request_system_action,
    set_runtime_value,
)


def test_runtime_queue_mode_is_persistent(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'runtime.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        assert get_runtime_value(session, "queue_mode", "running") == "running"
        set_runtime_value(session, "queue_mode", "paused")
    with db.Session() as session:
        assert get_runtime_value(session, "queue_mode", "running") == "paused"


def test_only_one_system_action_can_be_pending(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'runtime.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        assert request_system_action(session, "restart") is True
        assert request_system_action(session, "update") is False
        assert consume_system_action(session) == "restart"
        assert consume_system_action(session) is None


def test_download_manager_does_not_start_when_queue_is_paused(tmp_path):
    from socialvault.core.download_manager import DownloadManager

    class Logger:
        def info(self, *args, **kwargs): pass
        def warning(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass

    db = Database(f"sqlite:///{tmp_path/'queue.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        session.add(ApplicationSetting(key="queue_mode", value="paused"))
        session.commit()
        manager = DownloadManager(session, {}, Logger())
        assert manager.process_one() is False


def test_system_action_keeps_requesting_discord_user(tmp_path):
    from socialvault.services.runtime_state import consume_system_action_details

    db = Database(f"sqlite:///{tmp_path/'audit-runtime.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        assert request_system_action(
            session, "update", actor_id="123456", actor_name="Admin"
        ) is True
        details = consume_system_action_details(session)
        assert details == {
            "action": "update",
            "actor_id": "123456",
            "actor_name": "Admin",
        }
