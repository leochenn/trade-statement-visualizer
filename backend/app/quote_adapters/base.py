from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DailyQuotePayload:
    date: str
    open: str
    high: str
    low: str
    close: str
    volume: str | None = None
    amount: str | None = None


class QuoteAdapter(Protocol):
    source: str

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> list[DailyQuotePayload]:
        ...
