from decimal import Decimal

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
)
from app.services.trade_record_normalizer import (
    ORDER_BUY,
    ORDER_SELL,
    SIDE_BUY,
    SIDE_SELL,
    TradeRecordNormalizeError,
    build_unique_key,
    is_trade_record,
    normalize_record,
    order_side,
)


def test_trade_helpers_recognize_buy_and_sell_only() -> None:
    assert is_trade_record({FIELD_ORDER_TYPE: ORDER_BUY})
    assert is_trade_record({FIELD_ORDER_TYPE: ORDER_SELL})
    assert not is_trade_record({FIELD_ORDER_TYPE: "配号"})
    assert order_side({FIELD_ORDER_TYPE: ORDER_BUY}) == SIDE_BUY
    assert order_side({FIELD_ORDER_TYPE: ORDER_SELL}) == SIDE_SELL
    assert order_side({FIELD_ORDER_TYPE: "红利"}) is None


def test_build_unique_key_prefers_trade_id() -> None:
    record = _record()

    assert build_unique_key(record) == (
        "account:0272572042|trade_id:0101000014464460"
    )


def test_build_unique_key_uses_fallback_for_non_numeric_trade_id() -> None:
    record = _record()
    record[FIELD_TRADE_ID] = "成本调整"

    assert build_unique_key(record) == (
        "fallback:20240306|10:00:14|0272572042|002807|买入|3.920|1000|-3920.39"
    )


def test_build_unique_key_falls_back_to_stable_record_parts() -> None:
    record = _record()
    record[FIELD_TRADE_ID] = ""

    assert build_unique_key(record) == (
        "fallback:20240306|10:00:14|0272572042|002807|买入|3.920|1000|-3920.39"
    )


def test_normalize_record_parses_decimal_fields_and_fees() -> None:
    normalized = normalize_record(_record())

    assert normalized.source_line == 2
    assert normalized.unique_key == "account:0272572042|trade_id:0101000014464460"
    assert normalized.side == SIDE_BUY
    assert normalized.security_code == "002807"
    assert normalized.trade_price == Decimal("3.920")
    assert normalized.trade_quantity == Decimal("1000")
    assert normalized.trade_amount == Decimal("3920.00")
    assert normalized.cash_amount == Decimal("-3920.39")
    assert normalized.fees_total == Decimal("0.39")


def test_normalize_record_rejects_invalid_decimal() -> None:
    record = _record()
    record[FIELD_TRADE_PRICE] = "not-a-number"

    with pytest.raises(TradeRecordNormalizeError):
        normalize_record(record)


def _record() -> dict[str, str]:
    return {
        "_source_line": "2",
        FIELD_TRADE_DATE: "20240306",
        FIELD_TRADE_TIME: "10:00:14",
        FIELD_HOLDER_CODE: "0272572042",
        FIELD_SECURITY_CODE: "002807",
        FIELD_SECURITY_NAME: "江阴银行",
        FIELD_ORDER_TYPE: ORDER_BUY,
        FIELD_TRADE_PRICE: "3.920",
        FIELD_TRADE_QUANTITY: "1000",
        FIELD_TRADE_AMOUNT: "3920.00",
        FIELD_CASH_AMOUNT: "-3920.39",
        FIELD_COMMISSION: "0.39",
        FIELD_STAMP_TAX: "0.00",
        FIELD_TRANSFER_FEE: "0.00",
        FIELD_OTHER_FEE: "0.00",
        FIELD_TRADE_ID: "0101000014464460",
    }
