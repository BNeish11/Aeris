from pathlib import Path

from sqlalchemy import Engine, create_engine, event


def create_engine_for(environment: str, root: Path | None = None) -> Engine:
    if environment not in {"live", "test"}:
        raise ValueError("environment must be 'live' or 'test'")
    database_root = root or Path.cwd()
    database_path = database_root / f"{environment}.db"
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine
