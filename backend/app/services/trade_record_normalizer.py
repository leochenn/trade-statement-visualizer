from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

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


ORDER_BUY = "买入"
ORDER_SELL = "卖出"
SIDE_BUY = "buy"
SIDE_SELL = "sell"


class TradeRecordNormalizeError(ValueError):
    pass


@dataclass(frozen=True)
class NormalizedTradeRecord:
    source_line: int
    unique_key: str
    trade_id: str | None
    trade_date: str
    trade_time: str
    holder_code: str
    security_code: str
    security_name: str
    order_type: str
    side: str | None
    trade_price: Decimal
    trade_quantity: Decimal
    trade_amount: Decimal
    cash_amount: Decimal
    commission: Decimal
    stamp_tax: Decimal
    transfer_fee: Decimal
    other_fee: Decimal
    fees_total: Decimal


def is_trade_record(record: dict[str, str]) -> bool:
    return record.get(FIELD_ORDER_TYPE) in {ORDER_BUY, ORDER_SELL}


def order_side(record: dict[str, str]) -> str | None:
    order_type = record.get(FIELD_ORDER_TYPE)
    if order_type == ORDER_BUY:
        return SIDE_BUY
    if order_type == ORDER_SELL:
        return SIDE_SELL
    return None


def normalize_record(record: dict[str, str]) -> NormalizedTradeRecord:
    commission = to_decimal(record.get(FIELD_COMMISSION, ""))
    stamp_tax = to_decimal(record.get(FIELD_STAMP_TAX, ""))
    transfer_fee = to_decimal(record.get(FIELD_TRANSFER_FEE, ""))
    other_fee = to_decimal(record.get(FIELD_OTHER_FEE, ""))

    return NormalizedTradeRecord(
        source_line=to_int(record.get("_source_line", "")),
        unique_key=build_unique_key(record),
        trade_id=record.get(FIELD_TRADE_ID) or None,
        trade_date=require_text(record, FIELD_TRADE_DATE),
        trade_time=require_text(record, FIELD_TRADE_TIME),
        holder_code=require_text(record, FIELD_HOLDER_CODE),
        security_code=require_text(record, FIELD_SECURITY_CODE),
        security_name=require_text(record, FIELD_SECURITY_NAME),
        order_type=require_text(record, FIELD_ORDER_TYPE),
        side=order_side(record),
        trade_price=to_decimal(record.get(FIELD_TRADE_PRICE, "")),
        trade_quantity=to_decimal(record.get(FIELD_TRADE_QUANTITY, "")),
        trade_amount=to_decimal(record.get(FIELD_TRADE_AMOUNT, "")),
        cash_amount=to_decimal(record.get(FIELD_CASH_AMOUNT, "")),
        commission=commission,
        stamp_tax=stamp_tax,
        transfer_fee=transfer_fee,
        other_fee=other_fee,
        fees_total=commission + stamp_tax + transfer_fee + other_fee,
    )


def build_unique_key(record: dict[str, str]) -> str:
    trade_id = record.get(FIELD_TRADE_ID, "").strip()
    if is_reliable_trade_id(trade_id):
        holder_code = record.get(FIELD_HOLDER_CODE, "").strip()
        return f"account:{holder_code}|trade_id:{trade_id}"

    parts = [
        record.get(FIELD_TRADE_DATE, ""),
        record.get(FIELD_TRADE_TIME, ""),
        record.get(FIELD_HOLDER_CODE, ""),
        record.get(FIELD_SECURITY_CODE, ""),
        record.get(FIELD_ORDER_TYPE, ""),
        record.get(FIELD_TRADE_PRICE, ""),
        record.get(FIELD_TRADE_QUANTITY, ""),
        record.get(FIELD_CASH_AMOUNT, ""),
    ]
    return "fallback:" + "|".join(part.strip() for part in parts)


def is_reliable_trade_id(trade_id: str) -> bool:
    normalized = trade_id.strip()
    return normalized.isdigit() and normalized != "0"


def require_text(record: dict[str, str], field: str) -> str:
    value = record.get(field, "").strip()
    if not value:
        raise TradeRecordNormalizeError(f"字段不能为空: {field}")
    return value


def to_decimal(value: str) -> Decimal:
    try:
        return Decimal(value.strip().replace(",", ""))
    except (InvalidOperation, AttributeError) as exc:
        raise TradeRecordNormalizeError(f"无法解析数字字段: {value}") from exc


def to_int(value: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise TradeRecordNormalizeError(f"无法解析整数字段: {value}") from exc
