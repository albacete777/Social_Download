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



@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ('{"minimum_channel_check_interval_seconds": 0}', "minimum_channel_check_interval_seconds"),
        ('{"download_pause_min_seconds": -1}', "download_pause_min_seconds"),
        ('{"download_pause_max_seconds": "slow"}', "download_pause_max_seconds"),
        ('{"storage_limit_gb": NaN}', "storage_limit_gb"),
        ('{"ytdlp_update_hour": 2}', "ytdlp_update_hour"),
        ('{"quality": []}', "quality"),
        ('{"discord_webhook_mode": []}', "discord_webhook_mode"),
    ],
)
def test_invalid_runtime_settings_are_rejected_before_service_start(tmp_path, payload, message):
    path = tmp_path / "settings.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        load_settings(path)
