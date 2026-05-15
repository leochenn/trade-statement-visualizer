from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.db import models  # noqa: F401
from app.db.base import Base


def test_alembic_baseline_creates_current_schema(tmp_path) -> None:
    database_path = tmp_path / "migration.sqlite3"
    alembic_config = _alembic_config(database_path)

    command.upgrade(alembic_config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}", future=True)
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())

    assert set(Base.metadata.tables) <= table_names
    assert "alembic_version" in table_names
    assert inspector.get_unique_constraints("daily_quotes")[0]["name"] == (
        "uq_daily_quotes_code_date_adjust_source"
    )


def _alembic_config(database_path: Path) -> Config:
    backend_root = Path(__file__).resolve().parents[1]
    config = Config(str(backend_root / "alembic.ini"))
    config.set_main_option("script_location", str(backend_root / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    return config
