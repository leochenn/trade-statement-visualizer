from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.securities import get_quote_adapter
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import DailyQuote, Security
from app.db.session import get_db
from app.main import app
from app.quote_adapters.base import DailyQuotePayload, QuoteFetchResult
from app.services.import_service import ImportService
from tests.helpers import statement_row, write_statement_fixture


def test_chart_api_fetches_quotes_and_returns_markers(tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'quotes-api.sqlite3'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)
    statement = write_statement_fixture(
        tmp_path / "statement.xls",
        [
            statement_row(
                trade_time="10:00:00",
                security_code="002807",
                security_name="江阴银行",
                order_type="买入",
                trade_price="3.920",
                trade_quantity="1000",
                trade_amount="3920.00",
                cash_amount="-3920.39",
                commission="0.39",
                trade_id="4001",
            )
        ],
    )
    with testing_session() as db:
        ImportService(db).import_statement(statement, "statement.xls")

    adapter = _FakeQuoteAdapter(
        [
            DailyQuotePayload(
                date="20240306",
                open="3.95",
                high="4.01",
                low="3.90",
                close="3.98",
            )
        ]
    )

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_quote_adapter] = lambda: adapter
    try:
        client = TestClient(app)
        response = client.get("/api/securities/002807/chart")
        second_response = client.get("/api/securities/002807/chart")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["security"]["code"] == "002807"
    assert payload["quote_status"] == "cached"
    assert payload["quote_error_code"] is None
    assert payload["quote_sources"] == ["fake"]
    assert [quote["date"] for quote in payload["quotes"]] == ["20240306"]
    assert payload["markers"][0]["date"] == "20240306"
    assert payload["markers"][0]["side"] == "buy"
    assert len(adapter.calls) == 1
    assert second_response.status_code == 200


def test_clear_quote_cache_api_deletes_quotes_and_resets_status(tmp_path) -> None:
    engine, testing_session = _new_testing_db(tmp_path, "quotes-clear-api.sqlite3")
    statement = _write_single_statement(tmp_path, "clear-statement.xls")
    with testing_session() as db:
        ImportService(db).import_statement(statement, "clear-statement.xls")
        security = db.get(Security, "002807")
        security.quote_status = "failed"
        security.quote_error = "previous failure"
        security.quote_fetched_until = "20240308"
        db.add(
            DailyQuote(
                security_code="002807",
                trade_date="20240306",
                open="3.95",
                high="4.01",
                low="3.90",
                close="3.98",
                adjust_mode="none",
                source="fake",
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).delete("/api/securities/002807/quotes/cache")
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    assert response.status_code == 200
    payload = response.json()
    assert payload["deleted_quotes"] == 1
    assert payload["quote_status"] == "not_loaded"
    assert payload["security"]["quote_status"] == "not_loaded"
    assert payload["security"]["quote_error"] is None
    assert payload["security"]["quote_fetched_until"] is None


def test_clear_quote_cache_api_returns_404_for_missing_security(tmp_path) -> None:
    engine, testing_session = _new_testing_db(tmp_path, "quotes-clear-missing.sqlite3")

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).delete("/api/securities/999999/quotes/cache")
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    assert response.status_code == 404
    assert response.json()["detail"] == "证券不存在"


def _new_testing_db(tmp_path, file_name: str):
    engine = create_engine(
        f"sqlite:///{tmp_path / file_name}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autoflush=False, future=True)


def _write_single_statement(tmp_path, file_name: str):
    return write_statement_fixture(
        tmp_path / file_name,
        [
            statement_row(
                trade_time="10:00:00",
                security_code="002807",
                security_name="江阴银行",
                order_type="买入",
                trade_price="3.920",
                trade_quantity="1000",
                trade_amount="3920.00",
                cash_amount="-3920.39",
                commission="0.39",
                trade_id="4001",
            )
        ],
    )


class _FakeQuoteAdapter:
    source = "fake"
    source_candidates = ("fake",)

    def __init__(self, payloads: list[DailyQuotePayload]) -> None:
        self.payloads = payloads
        self.calls: list[tuple[str, str, str, str, str]] = []

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> QuoteFetchResult:
        self.calls.append((code, security_type, start_date, end_date, adjust))
        return QuoteFetchResult(
            source=self.source,
            quotes=[
                payload
                for payload in self.payloads
                if start_date <= payload.date <= end_date
            ],
        )
