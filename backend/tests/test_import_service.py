from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import ImportBatch, Security, TradeEvent, TradeRecord, UnrecognizedRecord
from app.services.import_service import ImportService
from tests.helpers import sample_statement_rows, statement_row, write_statement_fixture


def test_import_statement_persists_records_events_and_securities(tmp_path) -> None:
    statement = write_statement_fixture(tmp_path / "statement.xls", sample_statement_rows())
    db = _new_session(tmp_path)

    result = ImportService(db).import_statement(statement, "statement.xls")

    assert result.total_rows == 4
    assert result.inserted_rows == 4
    assert result.skipped_rows == 0
    assert result.trade_rows == 3
    assert result.recognized_symbols == 3
    assert result.unrecognized_rows == 0
    assert _count(db, ImportBatch) == 1
    assert _count(db, TradeRecord) == 4
    assert _count(db, TradeEvent) == 3
    assert _count(db, Security) == 3
    assert db.get(Security, "002807").buy_count == 1
    assert db.get(Security, "123167").sell_count == 1


def test_import_statement_is_idempotent_by_unique_key(tmp_path) -> None:
    statement = write_statement_fixture(tmp_path / "statement.xls", sample_statement_rows())
    db = _new_session(tmp_path)

    first = ImportService(db).import_statement(statement, "statement.xls")
    second = ImportService(db).import_statement(statement, "statement.xls")

    assert first.inserted_rows == 4
    assert second.inserted_rows == 0
    assert second.skipped_rows == 4
    assert second.trade_rows == 3
    assert second.recognized_symbols == 3
    assert _count(db, ImportBatch) == 2
    assert _count(db, TradeRecord) == 4
    assert _count(db, TradeEvent) == 3
    assert _count(db, Security) == 3


def test_import_statement_keeps_same_trade_id_from_different_accounts(tmp_path) -> None:
    first_statement = write_statement_fixture(
        tmp_path / "account-a.xls",
        [statement_row(holder_code="account-a", trade_id="9001")],
    )
    second_statement = write_statement_fixture(
        tmp_path / "account-b.xls",
        [
            statement_row(
                holder_code="account-b",
                trade_id="9001",
                trade_quantity="2000",
                trade_amount="7840.00",
                cash_amount="-7840.78",
            )
        ],
    )
    db = _new_session(tmp_path)

    first = ImportService(db).import_statement(first_statement, "account-a.xls")
    second = ImportService(db).import_statement(second_statement, "account-b.xls")

    assert first.inserted_rows == 1
    assert second.inserted_rows == 1
    assert _count(db, TradeRecord) == 2
    assert _count(db, TradeEvent) == 2
    security = db.get(Security, "002807")
    assert security is not None
    assert security.buy_count == 2


def test_import_statement_recognizes_legacy_key_for_same_account(tmp_path) -> None:
    statement = write_statement_fixture(
        tmp_path / "legacy.xls",
        [statement_row(holder_code="account-a", trade_id="9101")],
    )
    db = _new_session(tmp_path)
    ImportService(db).import_statement(statement, "legacy.xls")
    record = db.scalar(select(TradeRecord))
    assert record is not None
    record.unique_key = "trade_id:9101"
    db.commit()

    result = ImportService(db).import_statement(statement, "legacy.xls")

    assert result.inserted_rows == 0
    assert result.skipped_rows == 1
    assert _count(db, TradeRecord) == 1


def test_import_statement_archives_unrecognized_trade_rows(tmp_path) -> None:
    statement = write_statement_fixture(
        tmp_path / "statement.xls",
        [
            statement_row(
                security_code="070591",
                security_name="太能发债",
                order_type="买入",
                trade_id="T999",
            )
        ],
    )
    db = _new_session(tmp_path)

    result = ImportService(db).import_statement(statement, "statement.xls")

    assert result.total_rows == 1
    assert result.trade_rows == 1
    assert result.recognized_symbols == 0
    assert result.unrecognized_rows == 1
    assert _count(db, TradeRecord) == 1
    assert _count(db, TradeEvent) == 0
    assert _count(db, Security) == 0
    assert _count(db, UnrecognizedRecord) == 1


def _new_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.sqlite3'}", future=True)
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)
    return testing_session()


def _count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))
