from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from .models import Base

class Database:
    def __init__(self, url: str = "sqlite:///socialvault.sqlite3"):
        self.engine = create_engine(url, future=True, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
        if url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def set_sqlite_pragma(connection, _):
                cursor = connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.close()
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

    def initialize(self):
        """Create a fresh schema; legacy database migrations are intentionally not run."""
        Base.metadata.create_all(self.engine)

    def backup(self, destination: str | Path):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.engine.connect() as conn:
            raw = conn.connection.driver_connection
            target = __import__("sqlite3").connect(destination)
            try:
                raw.backup(target)
            finally:
                target.close()
