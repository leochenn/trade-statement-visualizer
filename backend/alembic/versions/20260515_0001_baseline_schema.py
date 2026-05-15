"""baseline schema

Revision ID: 20260515_0001
Revises:
Create Date: 2026-05-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260515_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("inserted_rows", sa.Integer(), nullable=False),
        sa.Column("skipped_rows", sa.Integer(), nullable=False),
        sa.Column("trade_rows", sa.Integer(), nullable=False),
        sa.Column("recognized_symbols", sa.Integer(), nullable=False),
        sa.Column("unrecognized_rows", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "securities",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("first_trade_date", sa.String(length=8), nullable=False),
        sa.Column("last_trade_date", sa.String(length=8), nullable=False),
        sa.Column("buy_count", sa.Integer(), nullable=False),
        sa.Column("sell_count", sa.Integer(), nullable=False),
        sa.Column("quote_status", sa.String(length=32), nullable=False),
        sa.Column("quote_error", sa.Text(), nullable=True),
        sa.Column("quote_fetched_until", sa.String(length=8), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_index(op.f("ix_securities_last_trade_date"), "securities", ["last_trade_date"], unique=False)
    op.create_index(op.f("ix_securities_type"), "securities", ["type"], unique=False)

    op.create_table(
        "daily_quotes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("security_code", sa.String(length=16), nullable=False),
        sa.Column("trade_date", sa.String(length=8), nullable=False),
        sa.Column("open", sa.String(length=64), nullable=False),
        sa.Column("high", sa.String(length=64), nullable=False),
        sa.Column("low", sa.String(length=64), nullable=False),
        sa.Column("close", sa.String(length=64), nullable=False),
        sa.Column("volume", sa.String(length=64), nullable=True),
        sa.Column("amount", sa.String(length=64), nullable=True),
        sa.Column("adjust_mode", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "security_code",
            "trade_date",
            "adjust_mode",
            "source",
            name="uq_daily_quotes_code_date_adjust_source",
        ),
    )
    op.create_index(op.f("ix_daily_quotes_security_code"), "daily_quotes", ["security_code"], unique=False)
    op.create_index(op.f("ix_daily_quotes_trade_date"), "daily_quotes", ["trade_date"], unique=False)

    op.create_table(
        "trade_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), nullable=False),
        sa.Column("source_line", sa.Integer(), nullable=False),
        sa.Column("unique_key", sa.String(length=512), nullable=False),
        sa.Column("trade_id", sa.String(length=128), nullable=True),
        sa.Column("trade_date", sa.String(length=8), nullable=False),
        sa.Column("trade_time", sa.String(length=8), nullable=False),
        sa.Column("holder_code", sa.String(length=64), nullable=False),
        sa.Column("security_code", sa.String(length=16), nullable=False),
        sa.Column("security_name", sa.String(length=128), nullable=False),
        sa.Column("order_type", sa.String(length=32), nullable=False),
        sa.Column("trade_price", sa.String(length=64), nullable=False),
        sa.Column("trade_quantity", sa.String(length=64), nullable=False),
        sa.Column("trade_amount", sa.String(length=64), nullable=False),
        sa.Column("cash_amount", sa.String(length=64), nullable=False),
        sa.Column("commission", sa.String(length=64), nullable=False),
        sa.Column("stamp_tax", sa.String(length=64), nullable=False),
        sa.Column("transfer_fee", sa.String(length=64), nullable=False),
        sa.Column("other_fee", sa.String(length=64), nullable=False),
        sa.Column("raw_payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("unique_key"),
    )
    op.create_index(op.f("ix_trade_records_import_batch_id"), "trade_records", ["import_batch_id"], unique=False)
    op.create_index(op.f("ix_trade_records_order_type"), "trade_records", ["order_type"], unique=False)
    op.create_index(op.f("ix_trade_records_security_code"), "trade_records", ["security_code"], unique=False)
    op.create_index(op.f("ix_trade_records_trade_date"), "trade_records", ["trade_date"], unique=False)
    op.create_index(op.f("ix_trade_records_trade_id"), "trade_records", ["trade_id"], unique=False)

    op.create_table(
        "trade_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trade_record_id", sa.Integer(), nullable=False),
        sa.Column("security_code", sa.String(length=16), nullable=False),
        sa.Column("security_name", sa.String(length=128), nullable=False),
        sa.Column("security_type", sa.String(length=32), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("trade_date", sa.String(length=8), nullable=False),
        sa.Column("trade_time", sa.String(length=8), nullable=False),
        sa.Column("price", sa.String(length=64), nullable=False),
        sa.Column("quantity", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.String(length=64), nullable=False),
        sa.Column("cash_amount", sa.String(length=64), nullable=False),
        sa.Column("fees_total", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["trade_record_id"], ["trade_records.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_record_id"),
    )
    op.create_index(op.f("ix_trade_events_security_code"), "trade_events", ["security_code"], unique=False)
    op.create_index(op.f("ix_trade_events_security_type"), "trade_events", ["security_type"], unique=False)
    op.create_index(op.f("ix_trade_events_side"), "trade_events", ["side"], unique=False)
    op.create_index(op.f("ix_trade_events_trade_date"), "trade_events", ["trade_date"], unique=False)

    op.create_table(
        "unrecognized_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trade_record_id", sa.Integer(), nullable=False),
        sa.Column("security_code", sa.String(length=16), nullable=False),
        sa.Column("security_name", sa.String(length=128), nullable=False),
        sa.Column("order_type", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["trade_record_id"], ["trade_records.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_record_id"),
    )
    op.create_index(op.f("ix_unrecognized_records_security_code"), "unrecognized_records", ["security_code"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_unrecognized_records_security_code"), table_name="unrecognized_records")
    op.drop_table("unrecognized_records")
    op.drop_index(op.f("ix_trade_events_trade_date"), table_name="trade_events")
    op.drop_index(op.f("ix_trade_events_side"), table_name="trade_events")
    op.drop_index(op.f("ix_trade_events_security_type"), table_name="trade_events")
    op.drop_index(op.f("ix_trade_events_security_code"), table_name="trade_events")
    op.drop_table("trade_events")
    op.drop_index(op.f("ix_trade_records_trade_id"), table_name="trade_records")
    op.drop_index(op.f("ix_trade_records_trade_date"), table_name="trade_records")
    op.drop_index(op.f("ix_trade_records_security_code"), table_name="trade_records")
    op.drop_index(op.f("ix_trade_records_order_type"), table_name="trade_records")
    op.drop_index(op.f("ix_trade_records_import_batch_id"), table_name="trade_records")
    op.drop_table("trade_records")
    op.drop_index(op.f("ix_daily_quotes_trade_date"), table_name="daily_quotes")
    op.drop_index(op.f("ix_daily_quotes_security_code"), table_name="daily_quotes")
    op.drop_table("daily_quotes")
    op.drop_index(op.f("ix_securities_type"), table_name="securities")
    op.drop_index(op.f("ix_securities_last_trade_date"), table_name="securities")
    op.drop_table("securities")
    op.drop_table("import_batches")
