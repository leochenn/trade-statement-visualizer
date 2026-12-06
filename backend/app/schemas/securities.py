from pydantic import BaseModel


class SecurityItem(BaseModel):
    code: str
    name: str
    type: str
    first_trade_date: str
    last_trade_date: str
    buy_count: int
    sell_count: int
    quote_status: str
    quote_error: str | None = None
    quote_fetched_until: str | None = None


class TradeGroupSummary(BaseModel):
    date: str
    side: str
    count: int
    quantity: str
    amount: str
    average_price: str | None
    cash_amount: str
    fees_total: str


class TradeDetail(BaseModel):
    trade_time: str
    price: str
    quantity: str
    amount: str
    cash_amount: str
    commission: str
    stamp_tax: str
    transfer_fee: str
    other_fee: str
    trade_id: str | None


class TradeGroupDetail(BaseModel):
    security: SecurityItem
    summary: TradeGroupSummary
    trades: list[TradeDetail]


class ClosedPositionSummary(BaseModel):
    buy_quantity: str
    sell_quantity: str
    buy_amount: str
    sell_amount: str
    gross_profit: str
    fees_total: str
    net_profit: str
    profit_rate: str | None
    estimated_commission: str | None
    commission_rule: str | None
