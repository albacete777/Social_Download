from pathlib import Path
from sqlalchemy import create_engine, event, inspect, text
from .models import QueueTask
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
        Base.metadata.create_all(self.engine)
        # Additive schema compatibility; this does not migrate or move media files.
        additions = {
            "queue_tasks": {
                "next_retry_at": QueueTask.__table__.c.next_retry_at.type,
            },
            "posts": {
                "content_type": Base.metadata.tables["posts"].c.content_type.type,
            },
        }
        inspector = inspect(self.engine)
        with self.engine.begin() as connection:
            for table, columns_to_add in additions.items():
                existing = {column["name"] for column in inspect(connection).get_columns(table)}
                for name, column_type in columns_to_add.items():
                    if name not in existing:
                        sql_type = self.engine.dialect.type_compiler.process(column_type)
                        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))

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
