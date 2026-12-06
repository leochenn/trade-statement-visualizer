from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import DailyQuote, Security
from app.quote_adapters.akshare_adapter import AkShareQuoteAdapter
from app.quote_adapters.base import (
    QUOTE_ERROR_PROVIDER_EMPTY,
    QUOTE_ERROR_UNKNOWN,
    DailyQuotePayload,
    QuoteAdapter,
    QuoteFetchError,
    QuoteFetchResult,
)
from app.services.security_service import (
    ClosedPositionSummary,
    SecurityService,
    SecuritySummary,
    TradeGroup,
)


ADJUST_MODE_NONE = "none"
QUOTE_LOOKBACK_DAYS = 45

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SecurityChart:
    security: SecuritySummary
    quote_status: str
    quote_error: str | None
    quote_error_code: str | None
    quote_sources: list[str]
    quotes: list[DailyQuote]
    markers: list[TradeGroup]
    closed_position: ClosedPositionSummary | None


@dataclass(frozen=True)
class QuoteCacheClearResult:
    security: Security
    deleted_quotes: int


class QuoteService:
    def __init__(
        self,
        db: Session,
        adapter: QuoteAdapter | None = None,
        today: date | None = None,
    ) -> None:
        self.db = db
        self.adapter = adapter or AkShareQuoteAdapter()
        self.today = today or date.today()

    def get_chart(
        self,
        code: str,
        *,
        force_refresh: bool = False,
        start_date: str | None = None,
    ) -> SecurityChart | None:
        security = self.db.get(Security, code)
        if security is None:
            return None

        security_service = SecurityService(self.db)
        if security_service.get_security_summary(code, start_date) is None:
            return None

        quote_error_code = self._ensure_quotes(
            security,
            force_refresh=force_refresh,
            start_date=start_date,
        )
        quotes = self._list_quotes(code, start_date=start_date)
        markers = security_service.list_trade_groups(code, start_date)
        summary = security_service.get_security_summary(code, start_date)
        if summary is None:
            return None
        return SecurityChart(
            security=summary,
            quote_status=security.quote_status,
            quote_error=security.quote_error,
            quote_error_code=quote_error_code,
            quote_sources=_unique_sources(quotes),
            quotes=quotes,
            markers=markers,
            closed_position=security_service.get_closed_position_summary(code, start_date),
        )

    def retry_quotes(
        self,
        code: str,
        *,
        start_date: str | None = None,
    ) -> SecurityChart | None:
        security = self.db.get(Security, code)
        if security is None:
            return None

        security.quote_status = "not_loaded"
        security.quote_error = None
        return self.get_chart(code, force_refresh=True, start_date=start_date)

    def clear_quote_cache(self, code: str) -> QuoteCacheClearResult | None:
        security = self.db.get(Security, code)
        if security is None:
            return None

        result = self.db.execute(delete(DailyQuote).where(DailyQuote.security_code == code))
        security.quote_status = "not_loaded"
        security.quote_error = None
        security.quote_fetched_until = None
        self.db.commit()
        return QuoteCacheClearResult(
            security=security,
            deleted_quotes=result.rowcount or 0,
        )

    def _ensure_quotes(
        self,
        security: Security,
        *,
        force_refresh: bool,
        start_date: str | None,
    ) -> str | None:
        target_start = start_date or _date_to_text(
            _parse_date(security.first_trade_date) - timedelta(days=QUOTE_LOOKBACK_DAYS)
        )
        target_end = _date_to_text(self.today)
        ranges = self._missing_ranges(security, target_start, target_end, force_refresh)
        if not ranges:
            if self._has_quotes(security.code) and security.quote_status != "cached":
                security.quote_status = "cached"
                security.quote_error = None
                self.db.commit()
            return None

        errors: list[str] = []
        error_codes: list[str] = []
        fetched_count = 0
        for start_date, end_date in ranges:
            if start_date > end_date:
                continue
            try:
                result = self.adapter.fetch_daily_quotes(
                    security.code,
                    security.type,
                    start_date,
                    end_date,
                    adjust=ADJUST_MODE_NONE,
                )
            except QuoteFetchError as caught:
                logger.warning(
                    "Quote fetch failed",
                    extra={
                        "code": security.code,
                        "security_type": security.type,
                        "error_code": caught.code,
                        "provider": caught.provider,
                        "start_date": start_date,
                        "end_date": end_date,
                        "original_error": repr(caught.original) if caught.original else None,
                    },
                )
                errors.append(caught.user_message)
                error_codes.append(caught.code)
                continue
            except Exception as caught:  # noqa: BLE001 - adapter errors must be persisted.
                logger.exception(
                    "Unexpected quote fetch failure",
                    extra={
                        "code": security.code,
                        "security_type": security.type,
                        "start_date": start_date,
                        "end_date": end_date,
                    },
                )
                errors.append("行情获取失败，详情请查看后端日志。")
                error_codes.append(QUOTE_ERROR_UNKNOWN)
                continue

            source, payloads = _coerce_fetch_result(result, self.adapter.source)
            fetched_count += len(payloads)
            for payload in payloads:
                self._upsert_quote(security.code, payload, source=source)

        self.db.flush()
        has_quotes = self._has_quotes(security.code)
        if errors:
            security.quote_status = "partial" if has_quotes else "failed"
            security.quote_error = _join_error_messages(errors)
            quote_error_code = error_codes[0] if error_codes else QUOTE_ERROR_UNKNOWN
        elif not has_quotes and fetched_count == 0:
            security.quote_status = "failed"
            security.quote_error = "行情源返回空数据，可能是代码、日期范围或源数据暂缺。"
            quote_error_code = QUOTE_ERROR_PROVIDER_EMPTY
        else:
            security.quote_status = "cached"
            security.quote_error = None
            security.quote_fetched_until = target_end
            quote_error_code = None

        self.db.commit()
        return quote_error_code

    def _missing_ranges(
        self,
        security: Security,
        target_start: str,
        target_end: str,
        force_refresh: bool,
    ) -> list[tuple[str, str]]:
        if force_refresh:
            return [(target_start, target_end)]

        min_date, max_date = self.db.execute(
            select(func.min(DailyQuote.trade_date), func.max(DailyQuote.trade_date)).where(
                DailyQuote.security_code == security.code,
                DailyQuote.adjust_mode == ADJUST_MODE_NONE,
                DailyQuote.source.in_(self._source_candidates()),
            )
        ).one()
        if min_date is None or max_date is None:
            return [(target_start, target_end)]

        if (
            security.quote_status == "cached"
            and security.quote_fetched_until is not None
            and security.quote_fetched_until >= target_end
        ):
            return []

        ranges: list[tuple[str, str]] = []
        if min_date > target_start:
            ranges.append((target_start, _shift_date(min_date, -1)))

        covered_until = security.quote_fetched_until or max_date
        if covered_until < target_end:
            ranges.append((_shift_date(covered_until, 1), target_end))
        return ranges

    def _upsert_quote(self, code: str, payload: DailyQuotePayload, *, source: str) -> None:
        existing = self.db.scalar(
            select(DailyQuote).where(
                DailyQuote.security_code == code,
                DailyQuote.trade_date == payload.date,
                DailyQuote.adjust_mode == ADJUST_MODE_NONE,
                DailyQuote.source == source,
            )
        )
        if existing is None:
            self.db.add(
                DailyQuote(
                    security_code=code,
                    trade_date=payload.date,
                    open=payload.open,
                    high=payload.high,
                    low=payload.low,
                    close=payload.close,
                    volume=payload.volume,
                    amount=payload.amount,
                    adjust_mode=ADJUST_MODE_NONE,
                    source=source,
                )
            )
            return

        existing.open = payload.open
        existing.high = payload.high
        existing.low = payload.low
        existing.close = payload.close
        existing.volume = payload.volume
        existing.amount = payload.amount
        existing.fetched_at = datetime.now()

    def _has_quotes(self, code: str) -> bool:
        quote_id = self.db.scalar(
            select(DailyQuote.id)
            .where(
                DailyQuote.security_code == code,
                DailyQuote.adjust_mode == ADJUST_MODE_NONE,
                DailyQuote.source.in_(self._source_candidates()),
            )
            .limit(1)
        )
        return quote_id is not None

    def _list_quotes(
        self,
        code: str,
        *,
        start_date: str | None = None,
    ) -> list[DailyQuote]:
        statement = select(DailyQuote).where(
            DailyQuote.security_code == code,
            DailyQuote.adjust_mode == ADJUST_MODE_NONE,
            DailyQuote.source.in_(self._source_candidates()),
        )
        if start_date:
            statement = statement.where(DailyQuote.trade_date >= start_date)
        rows = list(
            self.db.scalars(
                statement.order_by(
                    DailyQuote.trade_date.asc(),
                    DailyQuote.fetched_at.desc(),
                    DailyQuote.id.desc(),
                )
            )
        )
        quotes_by_date: dict[str, DailyQuote] = {}
        for row in rows:
            quotes_by_date.setdefault(row.trade_date, row)
        return list(quotes_by_date.values())

    def _source_candidates(self) -> tuple[str, ...]:
        return tuple(getattr(self.adapter, "source_candidates", (self.adapter.source,)))


def _parse_date(value: str) -> date:
    return date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def _date_to_text(value: date) -> str:
    return value.strftime("%Y%m%d")


def _shift_date(value: str, days: int) -> str:
    return _date_to_text(_parse_date(value) + timedelta(days=days))


def _coerce_fetch_result(
    result: QuoteFetchResult | list[DailyQuotePayload],
    fallback_source: str,
) -> tuple[str, list[DailyQuotePayload]]:
    if isinstance(result, QuoteFetchResult):
        return result.source, result.quotes
    return fallback_source, result


def _unique_sources(quotes: list[DailyQuote]) -> list[str]:
    sources: list[str] = []
    for quote in quotes:
        if quote.source not in sources:
            sources.append(quote.source)
    return sources


def _join_error_messages(errors: list[str]) -> str:
    unique_errors: list[str] = []
    for error in errors:
        if error and error not in unique_errors:
            unique_errors.append(error)
    return "; ".join(unique_errors)
