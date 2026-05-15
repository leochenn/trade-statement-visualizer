from __future__ import annotations

import importlib
import logging
from decimal import Decimal, InvalidOperation
from typing import Any

from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import RequestException, Timeout

from app.quote_adapters.base import (
    QUOTE_ERROR_NETWORK_UNREACHABLE,
    QUOTE_ERROR_PROVIDER_SCHEMA_CHANGED,
    QUOTE_ERROR_PROVIDER_TIMEOUT,
    QUOTE_ERROR_PROVIDER_UNAVAILABLE,
    QUOTE_ERROR_UNSUPPORTED_SECURITY_TYPE,
    DailyQuotePayload,
    QuoteFetchError,
    QuoteFetchResult,
)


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
SOURCE_AKSHARE_LEGACY = "akshare"
SOURCE_AKSHARE_EASTMONEY = "akshare:eastmoney"
SOURCE_AKSHARE_SINA = "akshare:sina"

logger = logging.getLogger(__name__)


def infer_market_prefix(code: str) -> str:
    if code.startswith(SH_PREFIXES):
        return "sh"
    if code.startswith(SZ_PREFIXES):
        return "sz"
    raise ValueError(f"无法推导证券市场前缀：{code}")


class AkShareQuoteAdapter:
    source = SOURCE_AKSHARE_LEGACY
    source_candidates = (
        SOURCE_AKSHARE_LEGACY,
        SOURCE_AKSHARE_EASTMONEY,
        SOURCE_AKSHARE_SINA,
    )

    def __init__(self, ak_module: Any | None = None) -> None:
        self.ak = ak_module or importlib.import_module("akshare")

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> QuoteFetchResult:
        ak_adjust = "" if adjust == "none" else adjust
        if security_type == "stock":
            return self._fetch_with_fallback(
                code=code,
                security_type=security_type,
                start_date=start_date,
                end_date=end_date,
                primary_source=SOURCE_AKSHARE_EASTMONEY,
                fallback_source=SOURCE_AKSHARE_SINA,
                primary_call=lambda: self.ak.stock_zh_a_hist(
                    symbol=code,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust=ak_adjust,
                ),
                fallback_call=lambda: self.ak.stock_zh_a_daily(
                    symbol=f"{infer_market_prefix(code)}{code}",
                    start_date=start_date,
                    end_date=end_date,
                    adjust=ak_adjust,
                ),
            )
        elif security_type == "etf":
            return self._fetch_with_fallback(
                code=code,
                security_type=security_type,
                start_date=start_date,
                end_date=end_date,
                primary_source=SOURCE_AKSHARE_EASTMONEY,
                fallback_source=SOURCE_AKSHARE_SINA,
                primary_call=lambda: self.ak.fund_etf_hist_em(
                    symbol=code,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust=ak_adjust,
                ),
                fallback_call=lambda: self.ak.fund_etf_hist_sina(
                    symbol=f"{infer_market_prefix(code)}{code}"
                ),
            )
        elif security_type == "convertible_bond":
            return self._fetch_single_source(
                code=code,
                security_type=security_type,
                start_date=start_date,
                end_date=end_date,
                source=SOURCE_AKSHARE_SINA,
                fetch_call=lambda: self.ak.bond_zh_hs_cov_daily(
                    symbol=f"{infer_market_prefix(code)}{code}"
                ),
            )
        else:
            raise QuoteFetchError(
                QUOTE_ERROR_UNSUPPORTED_SECURITY_TYPE,
                f"不支持的证券类型：{security_type}",
            )

    def _fetch_with_fallback(
        self,
        *,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        primary_source: str,
        fallback_source: str,
        primary_call,
        fallback_call,
    ) -> QuoteFetchResult:
        try:
            primary_quotes = _frame_to_quotes(
                primary_call(),
                start_date,
                end_date,
                primary_source,
            )
            if primary_quotes:
                return QuoteFetchResult(source=primary_source, quotes=primary_quotes)

            logger.warning(
                "Primary quote provider returned empty data; trying fallback",
                extra={
                    "code": code,
                    "security_type": security_type,
                    "source": primary_source,
                    "fallback_source": fallback_source,
                    "start_date": start_date,
                    "end_date": end_date,
                },
            )
        except QuoteFetchError:
            raise
        except _RECOVERABLE_PROVIDER_ERRORS as caught:
            logger.warning(
                "Primary quote provider failed; trying fallback",
                extra={
                    "code": code,
                    "security_type": security_type,
                    "source": primary_source,
                    "fallback_source": fallback_source,
                    "error": repr(caught),
                },
            )

        try:
            return QuoteFetchResult(
                source=fallback_source,
                quotes=_frame_to_quotes(
                    fallback_call(),
                    start_date,
                    end_date,
                    fallback_source,
                ),
            )
        except QuoteFetchError:
            raise
        except _RECOVERABLE_PROVIDER_ERRORS as caught:
            raise _quote_error_from_exception(caught, fallback_source) from caught

    def _fetch_single_source(
        self,
        *,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        source: str,
        fetch_call,
    ) -> QuoteFetchResult:
        try:
            return QuoteFetchResult(
                source=source,
                quotes=_frame_to_quotes(fetch_call(), start_date, end_date, source),
            )
        except QuoteFetchError:
            raise
        except _RECOVERABLE_PROVIDER_ERRORS as caught:
            logger.warning(
                "Quote provider failed",
                extra={
                    "code": code,
                    "security_type": security_type,
                    "source": source,
                    "error": repr(caught),
                },
            )
            raise _quote_error_from_exception(caught, source) from caught


_RECOVERABLE_PROVIDER_ERRORS = (
    RequestException,
    TimeoutError,
    OSError,
)


def _frame_to_quotes(
    frame: Any,
    start_date: str,
    end_date: str,
    source: str,
) -> list[DailyQuotePayload]:
    if frame is None or getattr(frame, "empty", False):
        return []

    quotes: list[DailyQuotePayload] = []
    rows_in_range = 0
    skipped_required_fields = 0
    for row in frame.to_dict("records"):
        quote_date = _normalize_date(_pick(row, ("日期", "date", "trade_date")))
        if not quote_date or quote_date < start_date or quote_date > end_date:
            continue

        rows_in_range += 1
        open_price = _normalize_number(_pick(row, ("开盘", "open")))
        high = _normalize_number(_pick(row, ("最高", "high")))
        low = _normalize_number(_pick(row, ("最低", "low")))
        close = _normalize_number(_pick(row, ("收盘", "close")))
        if not all((open_price, high, low, close)):
            skipped_required_fields += 1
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

    if rows_in_range > 0 and not quotes and skipped_required_fields == rows_in_range:
        raise QuoteFetchError(
            QUOTE_ERROR_PROVIDER_SCHEMA_CHANGED,
            f"{_source_label(source)} 返回字段无法解析，可能是 AkShare 或上游接口字段变化。",
            provider=source,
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
        return None

    text = str(value).strip().replace(",", "")
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None

    try:
        return format(Decimal(text), "f")
    except InvalidOperation:
        return None


def _quote_error_from_exception(caught: BaseException, source: str) -> QuoteFetchError:
    if isinstance(caught, (Timeout, TimeoutError)):
        return QuoteFetchError(
            QUOTE_ERROR_PROVIDER_TIMEOUT,
            f"{_source_label(source)}请求超时，请稍后重试或切换网络。",
            provider=source,
            original=caught,
        )
    if isinstance(caught, (RequestsConnectionError, ConnectionError, OSError)):
        return QuoteFetchError(
            QUOTE_ERROR_NETWORK_UNREACHABLE,
            f"{_source_label(source)}不可达，请检查本机网络、代理或 DNS 设置。",
            provider=source,
            original=caught,
        )
    if isinstance(caught, RequestException):
        return QuoteFetchError(
            QUOTE_ERROR_PROVIDER_UNAVAILABLE,
            f"{_source_label(source)}暂不可用，请稍后重试。",
            provider=source,
            original=caught,
        )
    return QuoteFetchError(
        QUOTE_ERROR_PROVIDER_UNAVAILABLE,
        f"{_source_label(source)}暂不可用，请稍后重试。",
        provider=source,
        original=caught,
    )


def _source_label(source: str) -> str:
    labels = {
        SOURCE_AKSHARE_EASTMONEY: "东方财富行情源",
        SOURCE_AKSHARE_SINA: "新浪行情源",
        SOURCE_AKSHARE_LEGACY: "AkShare 行情源",
    }
    return labels.get(source, source)
