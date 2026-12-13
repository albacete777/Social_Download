"""Migraciones ligeras: create_all crea tablas nuevas; cambios complejos requieren migración versionada."""
from .models import Base

def upgrade(engine):
    Base.metadata.create_all(engine)
