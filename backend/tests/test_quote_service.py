from datetime import date

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import DailyQuote, Security
from app.quote_adapters.base import (
    QUOTE_ERROR_NETWORK_UNREACHABLE,
    QUOTE_ERROR_PROVIDER_EMPTY,
    DailyQuotePayload,
    QuoteFetchError,
    QuoteFetchResult,
)
from app.services.import_service import ImportService
from app.services.quote_service import QuoteService
from tests.helpers import statement_row, write_statement_fixture


def test_quote_service_fetches_caches_and_returns_chart_markers(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)
    adapter = _FakeQuoteAdapter(
        [
            DailyQuotePayload(
                date="20240305",
                open="3.90",
                high="3.99",
                low="3.88",
                close="3.95",
                volume="10000",
                amount="39500.00",
            ),
            DailyQuotePayload(
                date="20240306",
                open="3.95",
                high="4.01",
                low="3.90",
                close="3.98",
            ),
        ]
    )

    chart = QuoteService(db, adapter=adapter, today=date(2024, 3, 8)).get_chart("002807")

    assert chart is not None
    assert adapter.calls == [("002807", "stock", "20240121", "20240308", "none")]
    assert chart.quote_status == "cached"
    assert chart.quote_error_code is None
    assert chart.quote_sources == ["fake"]
    assert [quote.trade_date for quote in chart.quotes] == ["20240305", "20240306"]
    assert chart.markers[0].date == "20240306"
    assert chart.markers[0].count == 2
    assert db.get(Security, "002807").quote_fetched_until == "20240308"
    assert _count_quotes(db) == 2

    second = QuoteService(db, adapter=adapter, today=date(2024, 3, 8)).get_chart("002807")

    assert second is not None
    assert len(adapter.calls) == 1
    assert _count_quotes(db) == 2


def test_quote_service_uses_and_returns_inclusive_start_date(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)
    adapter = _FakeQuoteAdapter(
        [
            DailyQuotePayload(
                date="20240305",
                open="3.90",
                high="3.99",
                low="3.88",
                close="3.95",
            ),
            DailyQuotePayload(
                date="20240306",
                open="3.95",
                high="4.01",
                low="3.90",
                close="3.98",
            ),
        ]
    )

    chart = QuoteService(db, adapter=adapter, today=date(2024, 3, 8)).get_chart(
        "002807",
        start_date="20240306",
    )

    assert chart is not None
    assert adapter.calls == [("002807", "stock", "20240306", "20240308", "none")]
    assert [quote.trade_date for quote in chart.quotes] == ["20240306"]
    assert chart.security.first_trade_date == "20240306"


def test_quote_service_records_failure_and_keeps_trade_markers(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)

    chart = QuoteService(
        db,
        adapter=_RaisingQuoteAdapter(),
        today=date(2024, 3, 8),
    ).get_chart("002807")

    assert chart is not None
    assert chart.quote_status == "failed"
    assert chart.quote_error_code == QUOTE_ERROR_NETWORK_UNREACHABLE
    assert "网络不可达" in (chart.quote_error or "")
    assert chart.quotes == []
    assert chart.markers[0].count == 2
    assert db.get(Security, "002807").quote_status == "failed"


def test_quote_service_records_empty_response_as_friendly_error(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)

    chart = QuoteService(
        db,
        adapter=_FakeQuoteAdapter([]),
        today=date(2024, 3, 8),
    ).get_chart("002807")

    assert chart is not None
    assert chart.quote_status == "failed"
    assert chart.quote_error_code == QUOTE_ERROR_PROVIDER_EMPTY
    assert "行情源返回空数据" in (chart.quote_error or "")
    assert chart.markers[0].count == 2


def test_quote_service_retry_clears_failure_and_refetches(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)
    security = db.get(Security, "002807")
    security.quote_status = "failed"
    security.quote_error = "previous failure"
    db.commit()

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

    chart = QuoteService(db, adapter=adapter, today=date(2024, 3, 8)).retry_quotes("002807")

    assert chart is not None
    assert chart.quote_status == "cached"
    assert chart.quote_error is None
    assert chart.quote_error_code is None
    assert adapter.calls == [("002807", "stock", "20240121", "20240308", "none")]


def test_quote_service_reads_legacy_and_provider_specific_sources(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)
    db.add(
        DailyQuote(
            security_code="002807",
            trade_date="20240305",
            open="3.80",
            high="3.90",
            low="3.70",
            close="3.85",
            adjust_mode="none",
            source="akshare",
        )
    )
    security = db.get(Security, "002807")
    security.quote_status = "cached"
    security.quote_fetched_until = "20240308"
    db.commit()

    adapter = _AkShareFamilyAdapter([])
    chart = QuoteService(db, adapter=adapter, today=date(2024, 3, 8)).get_chart("002807")

    assert chart is not None
    assert adapter.calls == []
    assert chart.quote_sources == ["akshare"]
    assert [quote.trade_date for quote in chart.quotes] == ["20240305"]


def test_quote_service_clear_quote_cache_resets_only_target_security(tmp_path) -> None:
    db = _new_session(tmp_path)
    _import_two_buy_rows(db, tmp_path)
    target_security = db.get(Security, "002807")
    target_security.quote_status = "failed"
    target_security.quote_error = "previous failure"
    target_security.quote_fetched_until = "20240308"
    db.add(
        Security(
            code="600000",
            name="浦发银行",
            type="stock",
            first_trade_date="20240306",
            last_trade_date="20240306",
            buy_count=1,
            sell_count=0,
            quote_status="cached",
            quote_fetched_until="20240308",
        )
    )
    db.add_all(
        [
            _quote("002807", "20240305"),
            _quote("002807", "20240306"),
            _quote("600000", "20240306"),
        ]
    )
    db.commit()

    result = QuoteService(db, adapter=_FakeQuoteAdapter([])).clear_quote_cache("002807")

    assert result is not None
    assert result.deleted_quotes == 2
    assert target_security.quote_status == "not_loaded"
    assert target_security.quote_error is None
    assert target_security.quote_fetched_until is None
    assert db.scalar(
        select(func.count())
        .select_from(DailyQuote)
        .where(DailyQuote.security_code == "002807")
    ) == 0
    assert db.scalar(
        select(func.count())
        .select_from(DailyQuote)
        .where(DailyQuote.security_code == "600000")
    ) == 1


def test_quote_service_clear_quote_cache_returns_none_for_missing_security(tmp_path) -> None:
    db = _new_session(tmp_path)

    result = QuoteService(db, adapter=_FakeQuoteAdapter([])).clear_quote_cache("999999")

    assert result is None


def _import_two_buy_rows(db, tmp_path) -> None:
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
                trade_id="3001",
            ),
            statement_row(
                trade_time="10:10:00",
                security_code="002807",
                security_name="江阴银行",
                order_type="买入",
                trade_price="3.930",
                trade_quantity="2000",
                trade_amount="7860.00",
                cash_amount="-7860.78",
                commission="0.78",
                trade_id="3002",
            ),
        ],
    )
    ImportService(db).import_statement(statement, "statement.xls")


def _new_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'quotes.sqlite3'}", future=True)
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)
    return testing_session()


def _count_quotes(db) -> int:
    return db.scalar(select(func.count()).select_from(DailyQuote))


def _quote(code: str, trade_date: str) -> DailyQuote:
    return DailyQuote(
        security_code=code,
        trade_date=trade_date,
        open="3.90",
        high="4.01",
        low="3.80",
        close="3.95",
        adjust_mode="none",
        source="fake",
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


class _RaisingQuoteAdapter:
    source = "fake"
    source_candidates = ("fake",)

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> QuoteFetchResult:
        raise QuoteFetchError(
            QUOTE_ERROR_NETWORK_UNREACHABLE,
            "网络不可达，请检查本机网络、代理或 DNS 设置。",
            provider=self.source,
        )


class _AkShareFamilyAdapter(_FakeQuoteAdapter):
    source = "akshare"
    source_candidates = ("akshare", "akshare:eastmoney", "akshare:sina")
