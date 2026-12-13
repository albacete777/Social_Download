import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.config import ConfigError, load_settings


def test_settings_defaults(tmp_path):
    p = tmp_path / "settings.json"
    settings = load_settings(p)
    assert settings["monitor_interval_seconds"] == 300
    assert settings["download_dir"] == "downloads"


def test_download_dir_must_be_non_empty(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"download_dir": "   "}', encoding="utf-8")
    with pytest.raises(ConfigError, match="download_dir"):
        load_settings(p)
