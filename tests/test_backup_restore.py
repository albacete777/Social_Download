import json
import sqlite3
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.services.backup import restore_backup


def _database(path, value):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
        connection.execute("INSERT INTO sample VALUES (?)", (value,))


def test_restore_backup_restores_database_and_nonsecret_config(tmp_path):
    current = tmp_path / "socialvault.sqlite3"
    backup = tmp_path / "socialvault-backup.sqlite3"
    _database(current, "current")
    _database(backup, "restored")

    config = tmp_path / "config"
    config.mkdir()
    (config / "settings.json").write_text('{"download_dir":"old"}', encoding="utf-8")
    (config / ".env").write_text("SECRET=keep-me", encoding="utf-8")
    archive = tmp_path / "backup.config.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("settings.json", json.dumps({"download_dir": "/media/usb"}))
        zipped.writestr("channels.txt", "https://youtube.com/@creator\n")

    safety = restore_backup(current, backup, archive, config)

    with sqlite3.connect(current) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "restored"
    assert safety is not None and safety.is_file()
    assert json.loads((config / "settings.json").read_text())["download_dir"] == "/media/usb"
    assert (config / "channels.txt").read_text() == "https://youtube.com/@creator\n"
    assert (config / ".env").read_text() == "SECRET=keep-me"


def test_restore_rejects_zip_paths_outside_allowed_config(tmp_path):
    current = tmp_path / "socialvault.sqlite3"
    backup = tmp_path / "socialvault-backup.sqlite3"
    _database(current, "current")
    _database(backup, "restored")
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("../.env", "SECRET=bad")

    try:
        restore_backup(current, backup, archive, tmp_path / "config")
    except ValueError as exc:
        assert "no permitidos" in str(exc)
    else:
        raise AssertionError("Se esperaba rechazar la ruta insegura")

    with sqlite3.connect(current) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "current"
