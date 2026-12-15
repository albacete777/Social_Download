import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.history_logger import HistoryLogger

def test_history_appends(tmp_path):
    log = HistoryLogger(tmp_path)
    log.log("INFO", "primero")
    log.log("SUCCESS", "segundo")
    text = (tmp_path / "historial.txt").read_text()
    assert "primero" in text and "segundo" in text
    assert text.index("primero") < text.index("segundo")
    assert "\\n" not in text
    assert text.count("\n") >= 4


def test_history_logger_mirrors_events_to_global_audit(tmp_path):
    from socialvault.database.database import Database
    from socialvault.database.models import AuditLog

    db = Database(f"sqlite:///{tmp_path/'history.sqlite3'}")
    db.initialize()
    logger = HistoryLogger(tmp_path / "Creator", session_factory=db.Session, actor_name="Creator")
    logger.log("ERROR", "Download failed", "Network unavailable")

    with db.Session() as session:
        record = session.query(AuditLog).one()
        assert record.actor_name == "Creator"
        assert record.action == "history:error"
        assert record.result == "ERROR"
        assert "Network unavailable" in record.details
