from pathlib import Path

from app.services.statement_parser import REQUIRED_FIELDS


def write_statement_fixture(path: Path, rows: list[list[str]]) -> Path:
    path.write_text(_format_statement([list(REQUIRED_FIELDS), *rows]), encoding="gb18030")
    return path


def statement_row(
    *,
    trade_date: str = "20240306",
    trade_time: str = "10:00:14",
    holder_code: str = "0272572042",
    security_code: str = "002807",
    security_name: str = "江阴银行",
    order_type: str = "买入",
    trade_price: str = "3.920",
    trade_quantity: str = "1000",
    trade_amount: str = "3920.00",
    cash_amount: str = "-3920.39",
    commission: str = "0.39",
    stamp_tax: str = "0.00",
    transfer_fee: str = "0.00",
    other_fee: str = "0.00",
    trade_id: str = "1001",
) -> list[str]:
    return [
        trade_date,
        trade_time,
        holder_code,
        security_code,
        security_name,
        order_type,
        trade_price,
        trade_quantity,
        trade_amount,
        cash_amount,
        commission,
        stamp_tax,
        transfer_fee,
        other_fee,
        trade_id,
    ]


def sample_statement_rows() -> list[list[str]]:
    return [
        statement_row(trade_id="1001"),
        statement_row(
            trade_time="10:10:14",
            security_code="123167",
            security_name="商络转债",
            order_type="卖出",
            trade_price="128.400",
            trade_quantity="50",
            trade_amount="6420.00",
            cash_amount="6419.49",
            commission="0.51",
            trade_id="1002",
        ),
        statement_row(
            trade_time="10:20:14",
            security_code="510300",
            security_name="沪深300ETF",
            order_type="买入",
            trade_price="3.583",
            trade_quantity="1000",
            trade_amount="3583.00",
            cash_amount="-3583.36",
            commission="0.36",
            trade_id="1003",
        ),
        statement_row(
            trade_time="00:00:00",
            security_code="756568",
            security_name="伟24配号",
            order_type="配号",
            trade_price="0.000",
            trade_quantity="1000",
            trade_amount="0.00",
            cash_amount="0.00",
            commission="0.00",
            trade_id="1004",
        ),
    ]


def _format_statement(rows: list[list[str]]) -> str:
    return "\n".join("\t".join(_format_cell(value) for value in row) for row in rows)


def _format_cell(value: str) -> str:
    if not value:
        return ""
    return f'="{value}"'
