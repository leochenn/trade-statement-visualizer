from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Security, TradeEvent, TradeRecord
from app.services.security_classifier import (
    SECURITY_CONVERTIBLE_BOND,
    SECURITY_ETF,
    SECURITY_STOCK,
)


MONEY_QUANTUM = Decimal("0.01")
RATE_QUANTUM = Decimal("0.01")


@dataclass(frozen=True)
class TradeGroup:
    date: str
    side: str
    count: int
    quantity: str
    amount: str
    average_price: str | None
    cash_amount: str
    fees_total: str


@dataclass(frozen=True)
class TradeDetailRow:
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


@dataclass(frozen=True)
class SecuritySummary:
    code: str
    name: str
    type: str
    first_trade_date: str
    last_trade_date: str
    buy_count: int
    sell_count: int
    quote_status: str
    quote_error: str | None
    quote_fetched_until: str | None


@dataclass(frozen=True)
class ClosedPositionSummary:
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


class SecurityService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_securities(
        self,
        *,
        query: str | None = None,
        security_type: str | None = None,
        sort: str = "last_trade_date",
        order: str = "desc",
        start_date: str | None = None,
    ) -> list[SecuritySummary]:
        statement = select(Security)
        if query:
            pattern = f"%{query.strip()}%"
            statement = statement.where(
                or_(Security.code.like(pattern), Security.name.like(pattern))
            )
        if security_type:
            statement = statement.where(Security.type == security_type)

        summaries = [
            summary
            for security in self.db.scalars(statement)
            if (summary := self._summarize_security(security, start_date)) is not None
        ]
        return self._sort_securities(summaries, sort, order)

    def get_security(self, code: str) -> Security | None:
        return self.db.get(Security, code)

    def get_security_summary(
        self,
        code: str,
        start_date: str | None = None,
    ) -> SecuritySummary | None:
        security = self.get_security(code)
        if security is None:
            return None
        return self._summarize_security(security, start_date)

    def list_trade_groups(
        self,
        code: str,
        start_date: str | None = None,
    ) -> list[TradeGroup]:
        statement = select(TradeEvent).where(TradeEvent.security_code == code)
        if start_date:
            statement = statement.where(TradeEvent.trade_date >= start_date)
        events = list(
            self.db.scalars(
                statement.order_by(TradeEvent.trade_date.desc(), TradeEvent.side.asc())
            )
        )
        return _group_events(events)

    def get_closed_position_summary(
        self,
        code: str,
        start_date: str | None = None,
    ) -> ClosedPositionSummary | None:
        security = self.get_security(code)
        if security is None:
            return None

        statement = select(TradeEvent).where(TradeEvent.security_code == code)
        if start_date:
            statement = statement.where(TradeEvent.trade_date >= start_date)
        events = list(self.db.scalars(statement))
        buy_events = [event for event in events if event.side == "buy"]
        sell_events = [event for event in events if event.side == "sell"]
        buy_quantity = _sum_absolute_decimal(event.quantity for event in buy_events)
        sell_quantity = _sum_absolute_decimal(event.quantity for event in sell_events)
        if buy_quantity == 0 or buy_quantity != sell_quantity:
            return None

        buy_amount = _sum_absolute_decimal(event.amount for event in buy_events)
        sell_amount = _sum_absolute_decimal(event.amount for event in sell_events)
        fees_total = _sum_absolute_decimal(event.fees_total for event in events)
        gross_profit = sell_amount - buy_amount
        net_profit = gross_profit - fees_total
        profit_rate = (
            None
            if buy_amount == 0
            else _format_decimal(net_profit / buy_amount * Decimal("100"), RATE_QUANTUM)
        )
        commission_rate, commission_minimum, commission_rule = _commission_rule(
            security.code,
            security.type,
        )
        estimated_commission = None
        if commission_rate is not None:
            estimated_commission_value = sum(
                (
                    _estimate_event_commission(
                        event,
                        commission_rate,
                        commission_minimum,
                    )
                    for event in events
                ),
                Decimal("0"),
            )
            estimated_commission = _format_decimal(
                estimated_commission_value,
                MONEY_QUANTUM,
            )

        return ClosedPositionSummary(
            buy_quantity=str(buy_quantity),
            sell_quantity=str(sell_quantity),
            buy_amount=_format_decimal(buy_amount, MONEY_QUANTUM),
            sell_amount=_format_decimal(sell_amount, MONEY_QUANTUM),
            gross_profit=_format_decimal(gross_profit, MONEY_QUANTUM),
            fees_total=_format_decimal(fees_total, MONEY_QUANTUM),
            net_profit=_format_decimal(net_profit, MONEY_QUANTUM),
            profit_rate=profit_rate,
            estimated_commission=estimated_commission,
            commission_rule=commission_rule,
        )

    def get_trade_group_detail(
        self,
        code: str,
        trade_date: str,
        side: str,
        start_date: str | None = None,
    ) -> tuple[TradeGroup, list[TradeDetailRow]] | None:
        if start_date and trade_date < start_date:
            return None
        rows = list(
            self.db.execute(
                select(TradeEvent, TradeRecord)
                .join(TradeRecord, TradeRecord.id == TradeEvent.trade_record_id)
                .where(
                    TradeEvent.security_code == code,
                    TradeEvent.trade_date == trade_date,
                    TradeEvent.side == side,
                )
                .order_by(TradeEvent.trade_time.asc(), TradeEvent.id.asc())
            )
        )
        if not rows:
            return None

        events = [event for event, _ in rows]
        group = _group_events(events)[0]
        details = [
            TradeDetailRow(
                trade_time=event.trade_time,
                price=event.price,
                quantity=event.quantity,
                amount=event.amount,
                cash_amount=event.cash_amount,
                commission=record.commission,
                stamp_tax=record.stamp_tax,
                transfer_fee=record.transfer_fee,
                other_fee=record.other_fee,
                trade_id=record.trade_id,
            )
            for event, record in rows
        ]
        return group, details

    def _summarize_security(
        self,
        security: Security,
        start_date: str | None,
    ) -> SecuritySummary | None:
        if not start_date:
            return _security_summary_from_model(security)

        events = list(
            self.db.scalars(
                select(TradeEvent).where(
                    TradeEvent.security_code == security.code,
                    TradeEvent.trade_date >= start_date,
                )
            )
        )
        if not events:
            return None

        latest_event = max(events, key=lambda event: (event.trade_date, event.trade_time))
        return SecuritySummary(
            code=security.code,
            name=latest_event.security_name,
            type=latest_event.security_type,
            first_trade_date=min(event.trade_date for event in events),
            last_trade_date=max(event.trade_date for event in events),
            buy_count=sum(1 for event in events if event.side == "buy"),
            sell_count=sum(1 for event in events if event.side == "sell"),
            quote_status=security.quote_status,
            quote_error=security.quote_error,
            quote_fetched_until=security.quote_fetched_until,
        )

    def _sort_securities(
        self,
        securities: list[SecuritySummary],
        sort: str,
        order: str,
    ) -> list[SecuritySummary]:
        key_functions = {
            "code": lambda security: security.code,
            "name": lambda security: security.name,
            "type": lambda security: security.type,
            "last_trade_date": lambda security: security.last_trade_date,
            "trade_count": lambda security: security.buy_count + security.sell_count,
        }
        key = key_functions.get(sort, key_functions["last_trade_date"])
        by_code = sorted(securities, key=lambda security: security.code)
        return sorted(by_code, key=key, reverse=order != "asc")


def _security_summary_from_model(security: Security) -> SecuritySummary:
    return SecuritySummary(
        code=security.code,
        name=security.name,
        type=security.type,
        first_trade_date=security.first_trade_date,
        last_trade_date=security.last_trade_date,
        buy_count=security.buy_count,
        sell_count=security.sell_count,
        quote_status=security.quote_status,
        quote_error=security.quote_error,
        quote_fetched_until=security.quote_fetched_until,
    )


def _group_events(events: list[TradeEvent]) -> list[TradeGroup]:
    grouped: dict[tuple[str, str], list[TradeEvent]] = {}
    for event in events:
        grouped.setdefault((event.trade_date, event.side), []).append(event)

    groups = []
    for (trade_date, side), items in grouped.items():
        groups.append(
            TradeGroup(
                date=trade_date,
                side=side,
                count=len(items),
                quantity=_sum_decimal(event.quantity for event in items),
                amount=_sum_decimal(event.amount for event in items),
                average_price=_average_price(items),
                cash_amount=_sum_decimal(event.cash_amount for event in items),
                fees_total=_sum_decimal(event.fees_total for event in items),
            )
        )

    return sorted(groups, key=lambda group: (group.date, group.side), reverse=True)


def _sum_decimal(values) -> str:
    return str(sum((Decimal(value) for value in values), Decimal("0")))


def _sum_absolute_decimal(values) -> Decimal:
    return sum((abs(Decimal(value)) for value in values), Decimal("0"))


def _format_decimal(value: Decimal, quantum: Decimal) -> str:
    return format(value.quantize(quantum, rounding=ROUND_HALF_UP), "f")


def _commission_rule(
    code: str,
    security_type: str,
) -> tuple[Decimal | None, Decimal | None, str | None]:
    if security_type == SECURITY_STOCK:
        return Decimal("0.0001154"), Decimal("0.20"), "股票：万1.154，单笔最低0.20"
    if security_type == SECURITY_ETF:
        return Decimal("0.0001"), None, "ETF：万1"
    if security_type == SECURITY_CONVERTIBLE_BOND and code.startswith("11"):
        return Decimal("0.000044"), None, "沪转债：万0.44，无0.5最低限制"
    return None, None, None


def _estimate_event_commission(
    event: TradeEvent,
    rate: Decimal,
    minimum: Decimal | None,
) -> Decimal:
    amount = abs(Decimal(event.amount))
    if amount == 0:
        return Decimal("0")
    commission = (amount * rate).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    if minimum is not None:
        commission = max(commission, minimum)
    return commission


def _average_price(events: list[TradeEvent]) -> str | None:
    quantity = sum(
        (abs(Decimal(event.quantity)) for event in events),
        Decimal("0"),
    )
    if quantity == 0:
        return None
    amount = sum(
        (abs(Decimal(event.amount)) for event in events),
        Decimal("0"),
    )
    return format(
        (amount / quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        "f",
    )
