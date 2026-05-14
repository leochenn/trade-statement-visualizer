from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models import Security
from app.db.session import get_db
from app.schemas.securities import (
    SecurityItem,
    TradeDetail,
    TradeGroupDetail,
    TradeGroupSummary,
)
from app.services.security_service import SecurityService


router = APIRouter(prefix="/securities", tags=["securities"])


@router.get("", response_model=list[SecurityItem])
def list_securities(
    query: str | None = None,
    type: str | None = Query(default=None),
    sort: str = "last_trade_date",
    order: str = "desc",
    db: Session = Depends(get_db),
) -> list[SecurityItem]:
    securities = SecurityService(db).list_securities(
        query=query,
        security_type=type,
        sort=sort,
        order=order,
    )
    return [_security_item(security) for security in securities]


@router.get("/{code}", response_model=SecurityItem)
def get_security(code: str, db: Session = Depends(get_db)) -> SecurityItem:
    security = SecurityService(db).get_security(code)
    if security is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return _security_item(security)


@router.get("/{code}/trade-groups", response_model=list[TradeGroupSummary])
def list_trade_groups(code: str, db: Session = Depends(get_db)) -> list[TradeGroupSummary]:
    service = SecurityService(db)
    if service.get_security(code) is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return [
        TradeGroupSummary(**group.__dict__)
        for group in service.list_trade_groups(code)
    ]


@router.get("/{code}/trade-groups/{trade_date}/{side}", response_model=TradeGroupDetail)
def get_trade_group_detail(
    code: str,
    trade_date: str,
    side: str,
    db: Session = Depends(get_db),
) -> TradeGroupDetail:
    service = SecurityService(db)
    security = service.get_security(code)
    if security is None:
        raise HTTPException(status_code=404, detail="证券不存在")

    result = service.get_trade_group_detail(code, trade_date, side)
    if result is None:
        raise HTTPException(status_code=404, detail="交易分组不存在")

    group, trades = result
    return TradeGroupDetail(
        security=_security_item(security),
        summary=TradeGroupSummary(**group.__dict__),
        trades=[TradeDetail(**trade.__dict__) for trade in trades],
    )


def _security_item(security: Security) -> SecurityItem:
    return SecurityItem(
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
