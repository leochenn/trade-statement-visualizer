from __future__ import annotations

import importlib
from decimal import Decimal, InvalidOperation
from typing import Any

from app.quote_adapters.base import DailyQuotePayload


SH_PREFIXES = (
    "110",
    "111",
    "113",
    "118",
    "510",
    "511",
    "512",
    "513",
    "515",
    "516",
    "517",
    "518",
    "519",
    "560",
    "561",
    "562",
    "563",
    "588",
    "589",
    "600",
    "601",
    "603",
    "605",
    "688",
    "689",
)
SZ_PREFIXES = ("000", "001", "002", "003", "159", "300", "301", "123", "127", "128")


def infer_market_prefix(code: str) -> str:
    if code.startswith(SH_PREFIXES):
        return "sh"
    if code.startswith(SZ_PREFIXES):
        return "sz"
    raise ValueError(f"无法推导证券市场前缀：{code}")


class AkShareQuoteAdapter:
    source = "akshare"

    def __init__(self, ak_module: Any | None = None) -> None:
        self.ak = ak_module or importlib.import_module("akshare")

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> list[DailyQuotePayload]:
        ak_adjust = "" if adjust == "none" else adjust
        if security_type == "stock":
            frame = self._fetch_stock(code, start_date, end_date, ak_adjust)
        elif security_type == "etf":
            frame = self._fetch_etf(code, start_date, end_date, ak_adjust)
        elif security_type == "convertible_bond":
            frame = self.ak.bond_zh_hs_cov_daily(symbol=f"{infer_market_prefix(code)}{code}")
        else:
            raise ValueError(f"不支持的证券类型：{security_type}")

        return _frame_to_quotes(frame, start_date, end_date)

    def _fetch_stock(self, code: str, start_date: str, end_date: str, adjust: str) -> Any:
        try:
            return self.ak.stock_zh_a_hist(
                symbol=code, period="daily",
                start_date=start_date, end_date=end_date, adjust=adjust,
            )
        except Exception:  # noqa: BLE001
            prefix = infer_market_prefix(code)
            return self.ak.stock_zh_a_daily(
                symbol=f"{prefix}{code}", start_date=start_date, end_date=end_date, adjust=adjust,
            )

    def _fetch_etf(self, code: str, start_date: str, end_date: str, adjust: str) -> Any:
        try:
            return self.ak.fund_etf_hist_em(
                symbol=code, period="daily",
                start_date=start_date, end_date=end_date, adjust=adjust,
            )
        except Exception:  # noqa: BLE001
            prefix = infer_market_prefix(code)
            return self.ak.fund_etf_hist_sina(symbol=f"{prefix}{code}")


def _frame_to_quotes(frame: Any, start_date: str, end_date: str) -> list[DailyQuotePayload]:
    if frame is None or getattr(frame, "empty", False):
        return []

    quotes: list[DailyQuotePayload] = []
    for row in frame.to_dict("records"):
        quote_date = _normalize_date(_pick(row, ("日期", "date", "trade_date")))
        if not quote_date or quote_date < start_date or quote_date > end_date:
            continue

        open_price = _normalize_number(_pick(row, ("开盘", "open")))
        high = _normalize_number(_pick(row, ("最高", "high")))
        low = _normalize_number(_pick(row, ("最低", "low")))
        close = _normalize_number(_pick(row, ("收盘", "close")))
        if not all((open_price, high, low, close)):
            continue

        quotes.append(
            DailyQuotePayload(
                date=quote_date,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=_normalize_number(_pick(row, ("成交量", "volume")), allow_none=True),
                amount=_normalize_number(_pick(row, ("成交额", "amount")), allow_none=True),
            )
        )

    return sorted(quotes, key=lambda quote: quote.date)


def _pick(row: dict[str, Any], names: tuple[str, ...]) -> Any:
    for name in names:
        if name in row:
            return row[name]
    return None


def _normalize_date(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y%m%d")

    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None
    digits = "".join(char for char in text if char.isdigit())
    return digits if len(digits) == 8 else None


def _normalize_number(value: Any, *, allow_none: bool = False) -> str | None:
    if value is None:
        return None if allow_none else "0"

    text = str(value).strip().replace(",", "")
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None if allow_none else "0"

    try:
        return format(Decimal(text), "f")
    except InvalidOperation:
        return None if allow_none else "0"
