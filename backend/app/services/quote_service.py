from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DailyQuote, Security
from app.quote_adapters.akshare_adapter import AkShareQuoteAdapter
from app.quote_adapters.base import DailyQuotePayload, QuoteAdapter
from app.services.security_service import SecurityService, TradeGroup


ADJUST_MODE_NONE = "none"
QUOTE_LOOKBACK_DAYS = 45


@dataclass(frozen=True)
class SecurityChart:
    security: Security
    quote_status: str
    quote_error: str | None
    quotes: list[DailyQuote]
    markers: list[TradeGroup]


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

    def get_chart(self, code: str, *, force_refresh: bool = False) -> SecurityChart | None:
        security = self.db.get(Security, code)
        if security is None:
            return None

        self._ensure_quotes(security, force_refresh=force_refresh)
        quotes = self._list_quotes(code)
        markers = SecurityService(self.db).list_trade_groups(code)
        return SecurityChart(
            security=security,
            quote_status=security.quote_status,
            quote_error=security.quote_error,
            quotes=quotes,
            markers=markers,
        )

    def retry_quotes(self, code: str) -> SecurityChart | None:
        security = self.db.get(Security, code)
        if security is None:
            return None

        security.quote_status = "not_loaded"
        security.quote_error = None
        return self.get_chart(code, force_refresh=True)

    def _ensure_quotes(self, security: Security, *, force_refresh: bool) -> None:
        target_start = _date_to_text(
            _parse_date(security.first_trade_date) - timedelta(days=QUOTE_LOOKBACK_DAYS)
        )
        target_end = _date_to_text(self.today)
        ranges = self._missing_ranges(security, target_start, target_end, force_refresh)
        if not ranges:
            if self._has_quotes(security.code) and security.quote_status != "cached":
                security.quote_status = "cached"
                security.quote_error = None
                self.db.commit()
            return

        errors: list[str] = []
        fetched_count = 0
        for start_date, end_date in ranges:
            if start_date > end_date:
                continue
            try:
                payloads = self.adapter.fetch_daily_quotes(
                    security.code,
                    security.type,
                    start_date,
                    end_date,
                    adjust=ADJUST_MODE_NONE,
                )
            except Exception as caught:  # noqa: BLE001 - adapter errors must be persisted.
                errors.append(str(caught))
                continue

            fetched_count += len(payloads)
            for payload in payloads:
                self._upsert_quote(security.code, payload)

        self.db.flush()
        has_quotes = self._has_quotes(security.code)
        if errors:
            security.quote_status = "partial" if has_quotes else "failed"
            security.quote_error = "; ".join(errors)
        elif not has_quotes and fetched_count == 0:
            security.quote_status = "failed"
            security.quote_error = "empty quote response"
        else:
            security.quote_status = "cached"
            security.quote_error = None
            security.quote_fetched_until = target_end

        self.db.commit()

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
                DailyQuote.source == self.adapter.source,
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

    def _upsert_quote(self, code: str, payload: DailyQuotePayload) -> None:
        existing = self.db.scalar(
            select(DailyQuote).where(
                DailyQuote.security_code == code,
                DailyQuote.trade_date == payload.date,
                DailyQuote.adjust_mode == ADJUST_MODE_NONE,
                DailyQuote.source == self.adapter.source,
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
                    source=self.adapter.source,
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
                DailyQuote.source == self.adapter.source,
            )
            .limit(1)
        )
        return quote_id is not None

    def _list_quotes(self, code: str) -> list[DailyQuote]:
        return list(
            self.db.scalars(
                select(DailyQuote)
                .where(
                    DailyQuote.security_code == code,
                    DailyQuote.adjust_mode == ADJUST_MODE_NONE,
                    DailyQuote.source == self.adapter.source,
                )
                .order_by(DailyQuote.trade_date.asc())
            )
        )


def _parse_date(value: str) -> date:
    return date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def _date_to_text(value: date) -> str:
    return value.strftime("%Y%m%d")


def _shift_date(value: str, days: int) -> str:
    return _date_to_text(_parse_date(value) + timedelta(days=days))
