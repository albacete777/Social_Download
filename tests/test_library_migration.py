import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Post, Download
from socialvault.services.library_migration import migrate_download_library


def test_migration_moves_legacy_creator_folder_into_configured_root(tmp_path):
    root = tmp_path / "configured-downloads"
    legacy = root / "Wrong creator name" / "youtube" / "videos" / "Broken title [post-1]"
    legacy.mkdir(parents=True)
    media = legacy / "random-file.mp4"
    media.write_bytes(b"video")
    (legacy / "random-file.json").write_text(
        '{"id": "post-1", "title": "Broken title"}', encoding="utf-8"
    )

    db = Database(f"sqlite:///{tmp_path / 'test.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        creator = Creator(name="Correct Creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.flush()
        post = Post(
            platform="youtube", channel_id=channel.id, original_id="post-1",
            title="Correct title", url="https://youtube.com/watch?v=post-1", status="DOWNLOADED",
        )
        session.add(post)
        session.flush()
        record = Download(post_id=post.id, path=str(root / "missing.mp4"), status="DOWNLOADED")
        session.add(record)
        session.commit()

        result = migrate_download_library(session, root)

        expected = root / "Correct Creator" / "youtube" / "videos" / "Correct title [post-1]" / "Correct title [post-1].mp4"
        assert result["recovered"] == 1
        assert expected.is_file()
        assert expected.read_bytes() == b"video"
        assert record.path == str(expected)
        assert not legacy.exists()


def test_migration_does_not_create_missing_mountpoint(tmp_path):
    missing = tmp_path / "unmounted-drive" / "downloads"
    db = Database(f"sqlite:///{tmp_path / 'empty.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        result = migrate_download_library(session, missing)
    assert result == {"moved": 0, "recovered": 0, "skipped": 0}
    assert not missing.exists()



def test_migration_moves_downloaded_shorts_from_videos_to_shorts(tmp_path):
    root = tmp_path / "user-selected-library"
    legacy_folder = root / "Creator" / "youtube" / "videos" / "Old title [short-1]"
    legacy_folder.mkdir(parents=True)
    media = legacy_folder / "random-name.mp4"
    media.write_bytes(b"short video")
    (legacy_folder / "random-name.json").write_text(
        '{"id": "short-1", "title": "Old title"}', encoding="utf-8"
    )

    db = Database(f"sqlite:///{tmp_path / 'shorts.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        creator = Creator(name="Creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.flush()
        post = Post(
            platform="youtube", channel_id=channel.id, original_id="short-1",
            title="Short title", url="https://www.youtube.com/shorts/short-1", status="DOWNLOADED",
        )
        session.add(post)
        session.flush()
        record = Download(post_id=post.id, path=str(media), status="DOWNLOADED")
        session.add(record)
        session.commit()

        result = migrate_download_library(session, root)

        expected = root / "Creator" / "youtube" / "shorts" / "Short title [short-1]" / "Short title [short-1].mp4"
        assert result["moved"] == 1
        assert expected.is_file()
        assert expected.read_bytes() == b"short video"
        assert record.path == str(expected)
        assert not legacy_folder.exists()
