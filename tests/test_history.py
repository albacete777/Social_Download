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
