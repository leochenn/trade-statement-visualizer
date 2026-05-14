from pathlib import Path

import pytest

from app.services.statement_parser import (
    FIELD_CASH_AMOUNT,
    FIELD_COMMISSION,
    FIELD_HOLDER_CODE,
    FIELD_ORDER_TYPE,
    FIELD_OTHER_FEE,
    FIELD_SECURITY_CODE,
    FIELD_SECURITY_NAME,
    FIELD_STAMP_TAX,
    FIELD_TRADE_AMOUNT,
    FIELD_TRADE_DATE,
    FIELD_TRADE_ID,
    FIELD_TRADE_PRICE,
    FIELD_TRADE_QUANTITY,
    FIELD_TRADE_TIME,
    FIELD_TRANSFER_FEE,
    REQUIRED_FIELDS,
    StatementParseError,
    clean_cell,
    parse_statement,
)


def test_clean_cell_preserves_code_string() -> None:
    assert clean_cell('="002807"') == "002807"
    assert clean_cell('="成交日期"') == "成交日期"
    assert clean_cell(" plain ") == "plain"


def test_parse_statement_reads_gb18030_tsv_and_ignores_empty_columns(tmp_path: Path) -> None:
    statement = tmp_path / "statement.xls"
    rows = [
        list(REQUIRED_FIELDS) + [""],
        [
            "20240306",
            "10:00:14",
            "0272572042",
            "002807",
            "江阴银行",
            "买入",
            "3.920",
            "1000",
            "3920.00",
            "-3920.39",
            "0.39",
            "0.00",
            "0.00",
            "0.00",
            "T001",
            "",
        ],
        [
            "20240306",
            "10:10:14",
            "0272572042",
            "123167",
            "商络转债",
            "卖出",
            "128.400",
            "50",
            "6420.00",
            "6419.49",
            "0.51",
            "0.00",
            "0.00",
            "0.00",
            "T002",
            "",
        ],
        [""] * 16,
    ]
    statement.write_text(_format_statement(rows), encoding="gb18030")

    parsed = parse_statement(statement)

    assert parsed.encoding == "gb18030"
    assert parsed.headers == list(REQUIRED_FIELDS)
    assert len(parsed.records) == 2
    assert parsed.records[0][FIELD_SECURITY_CODE] == "002807"
    assert parsed.records[0][FIELD_ORDER_TYPE] == "买入"
    assert parsed.records[0]["_source_line"] == "2"


def test_parse_statement_reports_missing_required_field(tmp_path: Path) -> None:
    statement = tmp_path / "invalid.xls"
    fields = [field for field in REQUIRED_FIELDS if field != FIELD_TRADE_ID]
    statement.write_text(_format_statement([fields]), encoding="gb18030")

    with pytest.raises(StatementParseError, match=FIELD_TRADE_ID):
        parse_statement(statement)


def _format_statement(rows: list[list[str]]) -> str:
    return "\n".join("\t".join(_format_cell(value) for value in row) for row in rows)


def _format_cell(value: str) -> str:
    if not value:
        return ""
    return f'="{value}"'
