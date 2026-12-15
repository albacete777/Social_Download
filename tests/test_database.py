import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from sqlalchemy import inspect
from socialvault.database.database import Database
from socialvault.database.models import Creator


def test_sqlite_persistence(tmp_path):
    db = Database(f"sqlite:///{tmp_path/'test.sqlite3'}")
    db.initialize()
    with db.Session() as session:
        session.add(Creator(name="demo"))
        session.commit()
    with db.Session() as session:
        assert session.query(Creator).count() == 1
    assert "content_type" in {column["name"] for column in inspect(db.engine).get_columns("posts")}
