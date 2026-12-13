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
        # Añade la fecha de reintento a bases existentes sin borrar datos.
        columns = {column["name"] for column in inspect(self.engine).get_columns("queue_tasks")}
        if "next_retry_at" not in columns:
            column_type = self.engine.dialect.type_compiler.process(
                QueueTask.__table__.c.next_retry_at.type
            )
            with self.engine.begin() as connection:
                connection.execute(text(
                    f"ALTER TABLE queue_tasks ADD COLUMN next_retry_at {column_type}"
                ))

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
