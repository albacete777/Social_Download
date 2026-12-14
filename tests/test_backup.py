import sys
from pathlib import Path
import zipfile

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.database.database import Database
from socialvault.services.backup import create_backup, prune_backups


def test_backup_contains_database_and_non_secret_configuration(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'socialvault.sqlite3'}")
    db.initialize()
    config = tmp_path / "config"
    config.mkdir()
    (config / "settings.json").write_text('{"download_dir":"downloads"}', encoding="utf-8")
    (config / "channels.txt").write_text("https://example.test/channel", encoding="utf-8")
    (config / ".env").write_text("SECRET=never-copy", encoding="utf-8")

    backup = create_backup(db, directory=tmp_path / "backups", config_dir=config)
    config_backup = backup.with_suffix(".config.zip")
    assert backup.is_file()
    assert config_backup.is_file()
    with zipfile.ZipFile(config_backup) as archive:
        assert set(archive.namelist()) == {"settings.json", "channels.txt"}
        assert "SECRET" not in archive.read("settings.json").decode()


def test_prune_backups_keeps_newest_database_backup(tmp_path):
    folder = tmp_path / "backups"
    folder.mkdir()
    old = folder / "socialvault-old.sqlite3"
    new = folder / "socialvault-new.sqlite3"
    old.write_bytes(b"old")
    new.write_bytes(b"new")
    old_config = old.with_suffix(".config.zip")
    old_config.write_bytes(b"config")
    import os, time
    os.utime(old, (time.time() - 10 * 86400, time.time() - 10 * 86400))

    removed = prune_backups(folder, retention_days=1)
    assert removed == [old]
    assert not old.exists()
    assert not old_config.exists()
    assert new.exists()
