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
    assert settings["download_retry_max_attempts"] == 0
    assert settings["download_retry_backoff_seconds"] == [300, 900, 1800, 2700, 3600, 4500, 5400, 6300, 7200]


def test_legacy_settings_without_retry_keys_are_compatible(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"download_dir": "my-videos", "max_retries": 3}', encoding="utf-8")
    settings = load_settings(p)
    assert settings["download_dir"] == "my-videos"
    assert settings["download_retry_max_attempts"] == 0
    assert settings["download_retry_backoff_seconds"][0] == 300


def test_download_dir_must_be_non_empty(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"download_dir": "   "}', encoding="utf-8")
    with pytest.raises(ConfigError, match="download_dir"):
        load_settings(p)


def test_download_retry_max_attempts_must_be_non_negative(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"download_retry_max_attempts": -1}', encoding="utf-8")
    with pytest.raises(ConfigError, match="download_retry_max_attempts"):
        load_settings(p)


def test_download_retry_backoff_must_be_positive_integers(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"download_retry_backoff_seconds": [300, 0]}', encoding="utf-8")
    with pytest.raises(ConfigError, match="download_retry_backoff_seconds"):
        load_settings(p)
