from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.db.models import Security, TradeEvent, TradeRecord


@dataclass(frozen=True)
class TradeGroup:
    date: str
    side: str
    count: int
    quantity: str
    amount: str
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
    ) -> list[Security]:
        statement = select(Security)
        if query:
            pattern = f"%{query.strip()}%"
            statement = statement.where(
                or_(Security.code.like(pattern), Security.name.like(pattern))
            )
        if security_type:
            statement = statement.where(Security.type == security_type)

        statement = self._apply_security_sort(statement, sort, order)
        return list(self.db.scalars(statement))

    def get_security(self, code: str) -> Security | None:
        return self.db.get(Security, code)

    def list_trade_groups(self, code: str) -> list[TradeGroup]:
        events = list(
            self.db.scalars(
                select(TradeEvent)
                .where(TradeEvent.security_code == code)
                .order_by(TradeEvent.trade_date.desc(), TradeEvent.side.asc())
            )
        )
        return _group_events(events)

    def get_trade_group_detail(
        self,
        code: str,
        trade_date: str,
        side: str,
    ) -> tuple[TradeGroup, list[TradeDetailRow]] | None:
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

    def _apply_security_sort(
        self,
        statement: Select[tuple[Security]],
        sort: str,
        order: str,
    ) -> Select[tuple[Security]]:
        sort_columns = {
            "code": Security.code,
            "name": Security.name,
            "type": Security.type,
            "last_trade_date": Security.last_trade_date,
            "trade_count": Security.buy_count + Security.sell_count,
        }
        column = sort_columns.get(sort, Security.last_trade_date)
        ordered_column = column.asc() if order == "asc" else column.desc()
        return statement.order_by(ordered_column, Security.code.asc())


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
                cash_amount=_sum_decimal(event.cash_amount for event in items),
                fees_total=_sum_decimal(event.fees_total for event in items),
            )
        )

    return sorted(groups, key=lambda group: (group.date, group.side), reverse=True)


def _sum_decimal(values) -> str:
    return str(sum((Decimal(value) for value in values), Decimal("0")))
