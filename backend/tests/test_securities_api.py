from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.import_service import ImportService
from tests.helpers import statement_row, write_statement_fixture


def test_securities_api_lists_filters_and_returns_trade_group_detail(tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'securities-api.sqlite3'}",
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
                trade_id="2001",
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
                trade_id="2002",
            ),
            statement_row(
                trade_time="10:20:00",
                security_code="510300",
                security_name="沪深300ETF",
                order_type="卖出",
                trade_price="3.583",
                trade_quantity="1000",
                trade_amount="3583.00",
                cash_amount="3582.64",
                commission="0.36",
                trade_id="2003",
            ),
        ],
    )

    with testing_session() as db:
        ImportService(db).import_statement(statement, "statement.xls")

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        securities = client.get("/api/securities").json()
        assert len(securities) == 2
        assert securities[0]["code"] in {"002807", "510300"}

        search_result = client.get("/api/securities", params={"query": "江阴"}).json()
        assert [item["code"] for item in search_result] == ["002807"]

        etf_result = client.get("/api/securities", params={"type": "etf"}).json()
        assert [item["code"] for item in etf_result] == ["510300"]

        detail = client.get("/api/securities/002807").json()
        assert detail["name"] == "江阴银行"
        assert detail["buy_count"] == 2
        assert detail["sell_count"] == 0

        groups = client.get("/api/securities/002807/trade-groups").json()
        assert groups == [
            {
                "date": "20240306",
                "side": "buy",
                "count": 2,
                "quantity": "3000",
                "amount": "11780.00",
                "average_price": "3.9267",
                "cash_amount": "-11781.17",
                "fees_total": "1.17",
            }
        ]

        group_detail = client.get("/api/securities/002807/trade-groups/20240306/buy").json()
        assert group_detail["security"]["code"] == "002807"
        assert group_detail["summary"]["count"] == 2
        assert [trade["trade_id"] for trade in group_detail["trades"]] == ["2001", "2002"]
        assert group_detail["trades"][0]["commission"] == "0.39"
    finally:
        app.dependency_overrides.clear()


def test_securities_api_returns_404_for_missing_security(tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'empty.sqlite3'}",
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
    try:
        client = TestClient(app)
        response = client.get("/api/securities/999999")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404


def test_securities_api_filters_summaries_and_groups_from_inclusive_start_date(
    tmp_path,
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'date-filter.sqlite3'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)
    statement = write_statement_fixture(
        tmp_path / "two-days.xls",
        [
            statement_row(trade_date="20240305", trade_id="7001"),
            statement_row(
                trade_date="20240306",
                order_type="卖出",
                trade_id="7002",
                cash_amount="3919.61",
            ),
        ],
    )
    with testing_session() as db:
        ImportService(db).import_statement(statement, "two-days.xls")

    def override_get_db() -> Generator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        filtered = client.get(
            "/api/securities",
            params={"start_date": "20240306"},
        )
        groups = client.get(
            "/api/securities/002807/trade-groups",
            params={"start_date": "20240306"},
        )
        empty = client.get(
            "/api/securities",
            params={"start_date": "20240307"},
        )
        invalid = client.get(
            "/api/securities",
            params={"start_date": "20240230"},
        )
    finally:
        app.dependency_overrides.clear()

    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0] == {
        "code": "002807",
        "name": "江阴银行",
        "type": "stock",
        "first_trade_date": "20240306",
        "last_trade_date": "20240306",
        "buy_count": 0,
        "sell_count": 1,
        "quote_status": "not_loaded",
        "quote_error": None,
        "quote_fetched_until": None,
    }
    assert groups.status_code == 200
    assert [(group["date"], group["side"]) for group in groups.json()] == [
        ("20240306", "sell")
    ]
    assert empty.json() == []
    assert invalid.status_code == 422
