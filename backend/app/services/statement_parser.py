from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


FIELD_TRADE_DATE = "成交日期"
FIELD_TRADE_TIME = "成交时间"
FIELD_HOLDER_CODE = "股东代码"
FIELD_SECURITY_CODE = "证券代码"
FIELD_SECURITY_NAME = "证券名称"
FIELD_ORDER_TYPE = "委托类别"
FIELD_TRADE_PRICE = "成交价格"
FIELD_TRADE_QUANTITY = "成交数量"
FIELD_TRADE_AMOUNT = "成交金额"
FIELD_CASH_AMOUNT = "发生金额"
FIELD_COMMISSION = "佣金"
FIELD_STAMP_TAX = "印花税"
FIELD_TRANSFER_FEE = "过户费"
FIELD_OTHER_FEE = "其他费"
FIELD_TRADE_ID = "成交编号"

REQUIRED_FIELDS = (
    FIELD_TRADE_DATE,
    FIELD_TRADE_TIME,
    FIELD_HOLDER_CODE,
    FIELD_SECURITY_CODE,
    FIELD_SECURITY_NAME,
    FIELD_ORDER_TYPE,
    FIELD_TRADE_PRICE,
    FIELD_TRADE_QUANTITY,
    FIELD_TRADE_AMOUNT,
    FIELD_CASH_AMOUNT,
    FIELD_COMMISSION,
    FIELD_STAMP_TAX,
    FIELD_TRANSFER_FEE,
    FIELD_OTHER_FEE,
    FIELD_TRADE_ID,
)


class StatementParseError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedStatement:
    records: list[dict[str, str]]
    headers: list[str]
    encoding: str


def clean_cell(value: object) -> str:
    if value is None:
        return ""

    text = str(value).strip()
    if text.startswith('="') and text.endswith('"'):
        return text[2:-1].strip()

    if text.startswith("="):
        text = text[1:]

    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1]

    return text.strip()


def read_text_with_fallback(path: Path) -> tuple[str, str]:
    last_error: UnicodeDecodeError | None = None

    for encoding in ("gb18030", "utf-8-sig", "utf-8"):
        try:
            return path.read_text(encoding=encoding), encoding
        except UnicodeDecodeError as exc:
            last_error = exc

    if last_error:
        raise StatementParseError(f"无法识别文件编码: {path}") from last_error

    raise StatementParseError(f"无法读取文件: {path}")


def parse_statement(path: str | Path) -> ParsedStatement:
    source_path = Path(path)
    text, encoding = read_text_with_fallback(source_path)
    raw_rows = list(csv.reader(text.splitlines(), delimiter="\t"))

    if not raw_rows:
        raise StatementParseError("交割单为空")

    max_width = max(len(row) for row in raw_rows)
    headers = _pad_row([clean_cell(value) for value in raw_rows[0]], max_width)
    body = [_pad_row([clean_cell(value) for value in row], max_width) for row in raw_rows[1:]]

    active_indices, active_headers = _active_columns(headers, body)
    validate_required_fields(active_headers)

    records = []
    for line_no, row in enumerate(body, start=2):
        if not any(row[index] for index in active_indices):
            continue

        record = {
            header: row[index]
            for header, index in zip(active_headers, active_indices, strict=True)
        }
        record["_source_line"] = str(line_no)
        records.append(record)

    return ParsedStatement(records=records, headers=active_headers, encoding=encoding)


def validate_required_fields(headers: Iterable[str]) -> None:
    header_set = set(headers)
    missing = [field for field in REQUIRED_FIELDS if field not in header_set]
    if missing:
        raise StatementParseError(f"交割单缺少必需字段: {', '.join(missing)}")


def _pad_row(row: list[str], width: int) -> list[str]:
    return [*row, *([""] * (width - len(row)))]


def _active_columns(headers: list[str], body: list[list[str]]) -> tuple[list[int], list[str]]:
    active_indices = []
    active_headers = []

    for index, header in enumerate(headers):
        values = [row[index] for row in body]
        if header or any(values):
            active_indices.append(index)
            active_headers.append(header or f"extra_{index + 1}")

    return active_indices, active_headers
