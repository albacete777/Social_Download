import sys
import hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel, Post, Download
from socialvault.services.duplicate_detector import reuse_identical_file


def test_identical_media_can_share_storage_without_losing_publication_path(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'duplicate.sqlite3'}")
    db.initialize()
    source = tmp_path / "source.mp4"
    source.write_bytes(b"identical bytes")
    target = tmp_path / "new-publication.mp4"
    target.write_bytes(b"identical bytes")
    with db.Session() as session:
        creator = Creator(name="creator")
        session.add(creator)
        session.flush()
        channel = Channel(creator_id=creator.id, platform="youtube", url="https://youtube.com/@creator")
        session.add(channel)
        session.flush()
        post = Post(platform="youtube", channel_id=channel.id, original_id="old")
        session.add(post)
        session.flush()
        session.add(Download(post_id=post.id, path=str(source), sha256="abc123", status="DOWNLOADED"))
        session.commit()
        digest = hashlib.sha256(b"identical bytes").hexdigest()
        session.query(Download).filter_by(sha256="abc123").update({"sha256": digest})
        session.commit()
        linked = reuse_identical_file(session, target, digest)
        assert linked == str(source)
        assert target.read_bytes() == source.read_bytes()
        assert target.stat().st_ino == source.stat().st_ino
