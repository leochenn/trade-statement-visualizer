from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import Security, TradeEvent, TradeRecord
from app.db.session import get_db
from app.main import app
from tests.helpers import sample_statement_rows, write_statement_fixture


def test_import_api_accepts_statement_upload(tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api-test.sqlite3'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    statement = write_statement_fixture(tmp_path / "statement.xls", sample_statement_rows())

    try:
        client = TestClient(app)
        with statement.open("rb") as file:
            response = client.post(
                "/api/imports",
                files={"file": ("statement.xls", file, "application/vnd.ms-excel")},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "batch_id": 1,
        "file_name": "statement.xls",
        "total_rows": 4,
        "inserted_rows": 4,
        "skipped_rows": 0,
        "trade_rows": 3,
        "recognized_symbols": 3,
        "unrecognized_rows": 0,
    }

    with testing_session() as db:
        assert db.scalar(select(func.count()).select_from(TradeRecord)) == 4
        assert db.scalar(select(func.count()).select_from(TradeEvent)) == 3
        assert db.scalar(select(func.count()).select_from(Security)) == 3
