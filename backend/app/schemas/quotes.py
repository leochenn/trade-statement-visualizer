from pydantic import BaseModel

from app.schemas.securities import SecurityItem, TradeGroupSummary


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
    quotes: list[DailyQuoteItem]
    markers: list[TradeGroupSummary]
