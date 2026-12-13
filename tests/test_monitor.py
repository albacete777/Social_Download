import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.database.database import Database
from socialvault.database.models import Creator, Channel
from socialvault.core.queue_manager import QueueManager

def test_queue_deduplication(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'db.sqlite3'}"); db.initialize()
    with db.Session() as s:
        c = Creator(name="creator"); s.add(c); s.flush()
        ch = Channel(creator_id=c.id, platform="youtube", url="https://youtube.com/@a"); s.add(ch); s.flush()
        from socialvault.database.models import Post
        p = Post(platform="youtube", channel_id=ch.id, original_id="1"); s.add(p); s.flush()
        q = QueueManager(s); a=q.enqueue(p); b=q.enqueue(p)
        assert a.id == b.id
