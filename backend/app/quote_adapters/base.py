from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


QUOTE_ERROR_DNS_PRIVATE_ADDRESS = "dns_private_address"
QUOTE_ERROR_NETWORK_UNREACHABLE = "network_unreachable"
QUOTE_ERROR_PROVIDER_TIMEOUT = "provider_timeout"
QUOTE_ERROR_PROVIDER_UNAVAILABLE = "provider_unavailable"
QUOTE_ERROR_PROVIDER_EMPTY = "provider_empty"
QUOTE_ERROR_PROVIDER_SCHEMA_CHANGED = "provider_schema_changed"
QUOTE_ERROR_UNSUPPORTED_SECURITY_TYPE = "unsupported_security_type"
QUOTE_ERROR_UNKNOWN = "unknown_quote_error"


@dataclass(frozen=True)
class DailyQuotePayload:
    date: str
    open: str
    high: str
    low: str
    close: str
    volume: str | None = None
    amount: str | None = None


@dataclass(frozen=True)
class QuoteFetchResult:
    source: str
    quotes: list[DailyQuotePayload]


class QuoteFetchError(RuntimeError):
    def __init__(
        self,
        code: str,
        user_message: str,
        *,
        provider: str | None = None,
        original: BaseException | None = None,
    ) -> None:
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message
        self.provider = provider
        self.original = original


class QuoteAdapter(Protocol):
    source: str
    source_candidates: tuple[str, ...]

    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> QuoteFetchResult:
        ...
