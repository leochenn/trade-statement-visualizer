from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ImportBatch, Security, TradeEvent, TradeRecord, UnrecognizedRecord
from app.services.security_classifier import (
    SECURITY_OTHER_OR_UNKNOWN,
    classify_record,
)
from app.services.statement_parser import (
    FIELD_ORDER_TYPE,
    FIELD_SECURITY_CODE,
    FIELD_SECURITY_NAME,
    parse_statement,
)
from app.services.trade_record_normalizer import (
    SIDE_BUY,
    SIDE_SELL,
    is_trade_record,
    normalize_record,
)


@dataclass(frozen=True)
class ImportResult:
    batch_id: int
    file_name: str
    total_rows: int
    inserted_rows: int
    skipped_rows: int
    trade_rows: int
    recognized_symbols: int
    unrecognized_rows: int


class ImportService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def import_statement(self, path: str | Path, file_name: str) -> ImportResult:
        source_path = Path(path)
        parsed = parse_statement(source_path)
        file_sha256 = _sha256_file(source_path)
        trade_records = [record for record in parsed.records if is_trade_record(record)]
        recognized_codes = {
            record[FIELD_SECURITY_CODE]
            for record in trade_records
            if classify_record(record) != SECURITY_OTHER_OR_UNKNOWN
        }
        unrecognized_rows = sum(
            1
            for record in trade_records
            if classify_record(record) == SECURITY_OTHER_OR_UNKNOWN
        )

        inserted_rows = 0
        skipped_rows = 0
        affected_codes: set[str] = set()

        with self.db.begin():
            batch = ImportBatch(
                file_name=file_name,
                file_sha256=file_sha256,
                total_rows=len(parsed.records),
                inserted_rows=0,
                skipped_rows=0,
                trade_rows=len(trade_records),
                recognized_symbols=len(recognized_codes),
                unrecognized_rows=unrecognized_rows,
                status="success",
            )
            self.db.add(batch)
            self.db.flush()

            for raw_record in parsed.records:
                normalized = normalize_record(raw_record)
                if self._record_exists(
                    normalized.unique_key,
                    trade_id=normalized.trade_id,
                    holder_code=normalized.holder_code,
                ):
                    skipped_rows += 1
                    continue

                trade_record = TradeRecord(
                    import_batch_id=batch.id,
                    source_line=normalized.source_line,
                    unique_key=normalized.unique_key,
                    trade_id=normalized.trade_id,
                    trade_date=normalized.trade_date,
                    trade_time=normalized.trade_time,
                    holder_code=normalized.holder_code,
                    security_code=normalized.security_code,
                    security_name=normalized.security_name,
                    order_type=normalized.order_type,
                    trade_price=str(normalized.trade_price),
                    trade_quantity=str(normalized.trade_quantity),
                    trade_amount=str(normalized.trade_amount),
                    cash_amount=str(normalized.cash_amount),
                    commission=str(normalized.commission),
                    stamp_tax=str(normalized.stamp_tax),
                    transfer_fee=str(normalized.transfer_fee),
                    other_fee=str(normalized.other_fee),
                    raw_payload=json.dumps(raw_record, ensure_ascii=False, sort_keys=True),
                )
                self.db.add(trade_record)
                self.db.flush()
                inserted_rows += 1

                if not is_trade_record(raw_record):
                    continue

                security_type = classify_record(raw_record)
                if security_type == SECURITY_OTHER_OR_UNKNOWN:
                    self.db.add(
                        UnrecognizedRecord(
                            trade_record_id=trade_record.id,
                            security_code=normalized.security_code,
                            security_name=normalized.security_name,
                            order_type=normalized.order_type,
                            reason="证券代码和名称未匹配股票、ETF 或可转债规则",
                        )
                    )
                    continue

                self.db.add(
                    TradeEvent(
                        trade_record_id=trade_record.id,
                        security_code=normalized.security_code,
                        security_name=normalized.security_name,
                        security_type=security_type,
                        side=normalized.side or "",
                        trade_date=normalized.trade_date,
                        trade_time=normalized.trade_time,
                        price=str(normalized.trade_price),
                        quantity=str(normalized.trade_quantity),
                        amount=str(normalized.trade_amount),
                        cash_amount=str(normalized.cash_amount),
                        fees_total=str(normalized.fees_total),
                    )
                )
                affected_codes.add(normalized.security_code)

            self.db.flush()
            for code in affected_codes:
                self._refresh_security(code)

            batch.inserted_rows = inserted_rows
            batch.skipped_rows = skipped_rows
            batch_id = batch.id

        return ImportResult(
            batch_id=batch_id,
            file_name=file_name,
            total_rows=len(parsed.records),
            inserted_rows=inserted_rows,
            skipped_rows=skipped_rows,
            trade_rows=len(trade_records),
            recognized_symbols=len(recognized_codes),
            unrecognized_rows=unrecognized_rows,
        )

    def _record_exists(
        self,
        unique_key: str,
        *,
        trade_id: str | None,
        holder_code: str,
    ) -> bool:
        existing_id = self.db.scalar(
            select(TradeRecord.id).where(TradeRecord.unique_key == unique_key).limit(1)
        )
        if existing_id is not None:
            return True

        # 兼容旧版本生成的全局成交编号去重键。只有账户也相同时才视为重复，
        # 避免不同账户恰好使用相同成交编号时丢失交易。
        if trade_id and unique_key.startswith("account:"):
            legacy_id = self.db.scalar(
                select(TradeRecord.id)
                .where(
                    TradeRecord.unique_key == f"trade_id:{trade_id}",
                    TradeRecord.holder_code == holder_code,
                )
                .limit(1)
            )
            return legacy_id is not None
        return False

    def _refresh_security(self, code: str) -> None:
        events = list(
            self.db.scalars(select(TradeEvent).where(TradeEvent.security_code == code))
        )
        if not events:
            return

        latest_event = max(events, key=lambda event: (event.trade_date, event.trade_time))
        security = self.db.get(Security, code)
        if security is None:
            security = Security(
                code=code,
                name=latest_event.security_name,
                type=latest_event.security_type,
                first_trade_date=min(event.trade_date for event in events),
                last_trade_date=max(event.trade_date for event in events),
                buy_count=sum(1 for event in events if event.side == SIDE_BUY),
                sell_count=sum(1 for event in events if event.side == SIDE_SELL),
                quote_status="not_loaded",
            )
            self.db.add(security)
            return

        security.name = latest_event.security_name
        security.type = latest_event.security_type
        security.first_trade_date = min(event.trade_date for event in events)
        security.last_trade_date = max(event.trade_date for event in events)
        security.buy_count = sum(1 for event in events if event.side == SIDE_BUY)
        security.sell_count = sum(1 for event in events if event.side == SIDE_SELL)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
