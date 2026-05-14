from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    inserted_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    trade_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recognized_symbols: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unrecognized_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="success")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    records: Mapped[list[TradeRecord]] = relationship(back_populates="import_batch")


class TradeRecord(Base):
    __tablename__ = "trade_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    import_batch_id: Mapped[int] = mapped_column(
        ForeignKey("import_batches.id"),
        nullable=False,
        index=True,
    )
    source_line: Mapped[int] = mapped_column(Integer, nullable=False)
    unique_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    trade_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    trade_date: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    trade_time: Mapped[str] = mapped_column(String(8), nullable=False)
    holder_code: Mapped[str] = mapped_column(String(64), nullable=False)
    security_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    security_name: Mapped[str] = mapped_column(String(128), nullable=False)
    order_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    trade_price: Mapped[str] = mapped_column(String(64), nullable=False)
    trade_quantity: Mapped[str] = mapped_column(String(64), nullable=False)
    trade_amount: Mapped[str] = mapped_column(String(64), nullable=False)
    cash_amount: Mapped[str] = mapped_column(String(64), nullable=False)
    commission: Mapped[str] = mapped_column(String(64), nullable=False)
    stamp_tax: Mapped[str] = mapped_column(String(64), nullable=False)
    transfer_fee: Mapped[str] = mapped_column(String(64), nullable=False)
    other_fee: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    import_batch: Mapped[ImportBatch] = relationship(back_populates="records")
    trade_event: Mapped[TradeEvent | None] = relationship(back_populates="trade_record")
    unrecognized_record: Mapped[UnrecognizedRecord | None] = relationship(
        back_populates="trade_record"
    )


class TradeEvent(Base):
    __tablename__ = "trade_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trade_record_id: Mapped[int] = mapped_column(
        ForeignKey("trade_records.id"),
        unique=True,
        nullable=False,
    )
    security_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    security_name: Mapped[str] = mapped_column(String(128), nullable=False)
    security_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    trade_date: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    trade_time: Mapped[str] = mapped_column(String(8), nullable=False)
    price: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[str] = mapped_column(String(64), nullable=False)
    cash_amount: Mapped[str] = mapped_column(String(64), nullable=False)
    fees_total: Mapped[str] = mapped_column(String(64), nullable=False)

    trade_record: Mapped[TradeRecord] = relationship(back_populates="trade_event")


class Security(Base):
    __tablename__ = "securities"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    first_trade_date: Mapped[str] = mapped_column(String(8), nullable=False)
    last_trade_date: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    buy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sell_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quote_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_loaded")
    quote_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    quote_fetched_until: Mapped[str | None] = mapped_column(String(8), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DailyQuote(Base):
    __tablename__ = "daily_quotes"
    __table_args__ = (
        UniqueConstraint(
            "security_code",
            "trade_date",
            "adjust_mode",
            "source",
            name="uq_daily_quotes_code_date_adjust_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    security_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    trade_date: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    open: Mapped[str] = mapped_column(String(64), nullable=False)
    high: Mapped[str] = mapped_column(String(64), nullable=False)
    low: Mapped[str] = mapped_column(String(64), nullable=False)
    close: Mapped[str] = mapped_column(String(64), nullable=False)
    volume: Mapped[str | None] = mapped_column(String(64), nullable=True)
    amount: Mapped[str | None] = mapped_column(String(64), nullable=True)
    adjust_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class UnrecognizedRecord(Base):
    __tablename__ = "unrecognized_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trade_record_id: Mapped[int] = mapped_column(
        ForeignKey("trade_records.id"),
        unique=True,
        nullable=False,
    )
    security_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    security_name: Mapped[str] = mapped_column(String(128), nullable=False)
    order_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    trade_record: Mapped[TradeRecord] = relationship(back_populates="unrecognized_record")
