import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.config import load_settings

def test_settings_defaults(tmp_path):
    p = tmp_path / "settings.json"
    settings = load_settings(p)
    assert settings["monitor_interval_seconds"] == 300
