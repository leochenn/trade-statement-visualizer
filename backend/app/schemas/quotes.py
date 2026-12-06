from pydantic import BaseModel

from app.schemas.securities import ClosedPositionSummary, SecurityItem, TradeGroupSummary


class DailyQuoteItem(BaseModel):
    date: str
    open: str
    high: str
    low: str
    close: str
    volume: str | None = None
    amount: str | None = None


class SecurityChartResponse(BaseModel):
    security: SecurityItem
    quote_status: str
    quote_error: str | None = None
    quote_error_code: str | None = None
    quote_sources: list[str] = []
    quotes: list[DailyQuoteItem]
    markers: list[TradeGroupSummary]
    closed_position: ClosedPositionSummary | None = None


class QuoteCacheClearResponse(BaseModel):
    security: SecurityItem
    deleted_quotes: int
    quote_status: str
