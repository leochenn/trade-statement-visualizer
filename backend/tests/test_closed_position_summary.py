import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.services.import_service import ImportService
from app.services.security_service import SecurityService
from tests.helpers import statement_row, write_statement_fixture


def test_closed_position_summary_calculates_profit_and_stock_minimum(tmp_path) -> None:
    db = _new_session(tmp_path)
    statement = write_statement_fixture(
        tmp_path / "closed-stock.xls",
        [
            statement_row(
                trade_date="20240305",
                trade_time="10:00:00",
                trade_price="10.00",
                trade_quantity="10",
                trade_amount="100.00",
                cash_amount="-100.20",
                commission="0.20",
                trade_id="8001",
            ),
            statement_row(
                trade_date="20240306",
                trade_time="10:00:00",
                order_type="卖出",
                trade_price="11.00",
                trade_quantity="10",
                trade_amount="110.00",
                cash_amount="109.80",
                commission="0.20",
                trade_id="8002",
            ),
        ],
    )
    ImportService(db).import_statement(statement, "closed-stock.xls")

    summary = SecurityService(db).get_closed_position_summary("002807")

    assert summary is not None
    assert summary.buy_quantity == "10"
    assert summary.sell_quantity == "10"
    assert summary.gross_profit == "10.00"
    assert summary.fees_total == "0.40"
    assert summary.net_profit == "9.60"
    assert summary.profit_rate == "9.60"
    assert summary.estimated_commission == "0.40"
    assert summary.commission_rule == "股票：万1.154，单笔最低0.20"
    assert (
        SecurityService(db).get_closed_position_summary(
            "002807",
            start_date="20240306",
        )
        is None
    )


@pytest.mark.parametrize(
    ("code", "name", "expected_commission", "expected_rule"),
    [
        ("510300", "沪深300ETF", "2.10", "ETF：万1"),
        ("113000", "测试转债", "0.92", "沪转债：万0.44，无0.5最低限制"),
    ],
)
def test_closed_position_summary_applies_security_fee_rule(
    tmp_path,
    code: str,
    name: str,
    expected_commission: str,
    expected_rule: str,
) -> None:
    db = _new_session(tmp_path)
    statement = write_statement_fixture(
        tmp_path / f"{code}.xls",
        [
            statement_row(
                security_code=code,
                security_name=name,
                trade_price="10.00",
                trade_quantity="1000",
                trade_amount="10000.00",
                cash_amount="-10000.20",
                commission="0.20",
                trade_id="8101",
            ),
            statement_row(
                trade_time="11:00:00",
                security_code=code,
                security_name=name,
                order_type="卖出",
                trade_price="11.00",
                trade_quantity="1000",
                trade_amount="11000.00",
                cash_amount="10999.80",
                commission="0.20",
                trade_id="8102",
            ),
        ],
    )
    ImportService(db).import_statement(statement, f"{code}.xls")

    summary = SecurityService(db).get_closed_position_summary(code)

    assert summary is not None
    assert summary.estimated_commission == expected_commission
    assert summary.commission_rule == expected_rule


def _new_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'closed.sqlite3'}", future=True)
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, future=True)
    return testing_session()
