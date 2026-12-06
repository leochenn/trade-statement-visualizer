from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models import Security
from app.db.session import get_db
from app.quote_adapters.akshare_adapter import AkShareQuoteAdapter
from app.quote_adapters.base import QuoteAdapter
from app.schemas.quotes import DailyQuoteItem, QuoteCacheClearResponse, SecurityChartResponse
from app.schemas.securities import (
    ClosedPositionSummary,
    SecurityItem,
    TradeDetail,
    TradeGroupDetail,
    TradeGroupSummary,
)
from app.services.quote_service import QuoteService, SecurityChart
from app.services.security_service import SecurityService, SecuritySummary


router = APIRouter(prefix="/securities", tags=["securities"])


def get_quote_adapter() -> QuoteAdapter:
    return AkShareQuoteAdapter()


@router.get("", response_model=list[SecurityItem])
def list_securities(
    query: str | None = None,
    type: str | None = Query(default=None),
    sort: str = "last_trade_date",
    order: str = "desc",
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
) -> list[SecurityItem]:
    start_date = _validate_start_date(start_date)
    securities = SecurityService(db).list_securities(
        query=query,
        security_type=type,
        sort=sort,
        order=order,
        start_date=start_date,
    )
    return [_security_item(security) for security in securities]


@router.get("/{code}", response_model=SecurityItem)
def get_security(
    code: str,
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
) -> SecurityItem:
    start_date = _validate_start_date(start_date)
    security = SecurityService(db).get_security_summary(code, start_date)
    if security is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return _security_item(security)


@router.get("/{code}/trade-groups", response_model=list[TradeGroupSummary])
def list_trade_groups(
    code: str,
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
) -> list[TradeGroupSummary]:
    start_date = _validate_start_date(start_date)
    service = SecurityService(db)
    if service.get_security_summary(code, start_date) is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return [
        TradeGroupSummary(**group.__dict__)
        for group in service.list_trade_groups(code, start_date)
    ]


@router.get("/{code}/trade-groups/{trade_date}/{side}", response_model=TradeGroupDetail)
def get_trade_group_detail(
    code: str,
    trade_date: str,
    side: str,
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
) -> TradeGroupDetail:
    start_date = _validate_start_date(start_date)
    service = SecurityService(db)
    security = service.get_security_summary(code, start_date)
    if security is None:
        raise HTTPException(status_code=404, detail="证券不存在")

    result = service.get_trade_group_detail(code, trade_date, side, start_date)
    if result is None:
        raise HTTPException(status_code=404, detail="交易分组不存在")

    group, trades = result
    return TradeGroupDetail(
        security=_security_item(security),
        summary=TradeGroupSummary(**group.__dict__),
        trades=[TradeDetail(**trade.__dict__) for trade in trades],
    )


@router.get("/{code}/chart", response_model=SecurityChartResponse)
def get_security_chart(
    code: str,
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
    adapter: QuoteAdapter = Depends(get_quote_adapter),
) -> SecurityChartResponse:
    start_date = _validate_start_date(start_date)
    chart = QuoteService(db, adapter=adapter).get_chart(code, start_date=start_date)
    if chart is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return _chart_response(chart)


@router.post("/{code}/quotes/retry", response_model=SecurityChartResponse)
def retry_security_quotes(
    code: str,
    start_date: str | None = Query(default=None, pattern=r"^\d{8}$"),
    db: Session = Depends(get_db),
    adapter: QuoteAdapter = Depends(get_quote_adapter),
) -> SecurityChartResponse:
    start_date = _validate_start_date(start_date)
    chart = QuoteService(db, adapter=adapter).retry_quotes(code, start_date=start_date)
    if chart is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return _chart_response(chart)


@router.delete("/{code}/quotes/cache", response_model=QuoteCacheClearResponse)
def clear_security_quote_cache(
    code: str,
    db: Session = Depends(get_db),
) -> QuoteCacheClearResponse:
    result = QuoteService(db).clear_quote_cache(code)
    if result is None:
        raise HTTPException(status_code=404, detail="证券不存在")
    return QuoteCacheClearResponse(
        security=_security_item(result.security),
        deleted_quotes=result.deleted_quotes,
        quote_status=result.security.quote_status,
    )


def _security_item(security: Security | SecuritySummary) -> SecurityItem:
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


def _validate_start_date(start_date: str | None) -> str | None:
    if start_date is None:
        return None
    try:
        datetime.strptime(start_date, "%Y%m%d")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="起始日期不是有效日期") from exc
    return start_date


def _chart_response(chart: SecurityChart) -> SecurityChartResponse:
    return SecurityChartResponse(
        security=_security_item(chart.security),
        quote_status=chart.quote_status,
        quote_error=chart.quote_error,
        quote_error_code=chart.quote_error_code,
        quote_sources=chart.quote_sources,
        quotes=[
            DailyQuoteItem(
                date=quote.trade_date,
                open=quote.open,
                high=quote.high,
                low=quote.low,
                close=quote.close,
                volume=quote.volume,
                amount=quote.amount,
            )
            for quote in chart.quotes
        ],
        markers=[TradeGroupSummary(**marker.__dict__) for marker in chart.markers],
        closed_position=(
            ClosedPositionSummary(**chart.closed_position.__dict__)
            if chart.closed_position
            else None
        ),
    )
