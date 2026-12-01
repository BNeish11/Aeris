from sqlalchemy import create_engine

from .models import Base


def create_schema(engine) -> None:
    Base.metadata.create_all(engine)
