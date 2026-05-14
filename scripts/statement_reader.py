#!/usr/bin/env python3
"""Read and summarize broker trade statement files.

The sample statement uses an .xls extension, but the actual payload is
GB18030-encoded tab-separated text. Cells are wrapped as ="..." to prevent
spreadsheet applications from coercing codes and numeric values.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable


FIELD_TRADE_DATE = "\u6210\u4ea4\u65e5\u671f"
FIELD_TRADE_TIME = "\u6210\u4ea4\u65f6\u95f4"
FIELD_HOLDER_CODE = "\u80a1\u4e1c\u4ee3\u7801"
FIELD_SECURITY_CODE = "\u8bc1\u5238\u4ee3\u7801"
FIELD_SECURITY_NAME = "\u8bc1\u5238\u540d\u79f0"
FIELD_ORDER_TYPE = "\u59d4\u6258\u7c7b\u522b"
FIELD_TRADE_PRICE = "\u6210\u4ea4\u4ef7\u683c"
FIELD_TRADE_QUANTITY = "\u6210\u4ea4\u6570\u91cf"
FIELD_TRADE_AMOUNT = "\u6210\u4ea4\u91d1\u989d"
FIELD_CASH_AMOUNT = "\u53d1\u751f\u91d1\u989d"
FIELD_COMMISSION = "\u4f63\u91d1"
FIELD_STAMP_TAX = "\u5370\u82b1\u7a0e"
FIELD_TRANSFER_FEE = "\u8fc7\u6237\u8d39"
FIELD_OTHER_FEE = "\u5176\u4ed6\u8d39"
FIELD_TRADE_ID = "\u6210\u4ea4\u7f16\u53f7"

ORDER_BUY = "\u4e70\u5165"
ORDER_SELL = "\u5356\u51fa"

SECURITY_STOCK = "stock"
SECURITY_ETF = "etf"
SECURITY_CONVERTIBLE_BOND = "convertible_bond"
SECURITY_OTHER_OR_UNKNOWN = "other_or_unknown"

TEXT_CONVERTIBLE_BOND = "\u8f6c\u503a"
TEXT_FUND = "\u57fa\u91d1"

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

STOCK_PREFIXES = (
    "000",
    "001",
    "002",
    "003",
    "300",
    "301",
    "600",
    "601",
    "603",
    "605",
    "688",
    "689",
)
ETF_PREFIXES = (
    "159",
    "510",
    "511",
    "512",
    "513",
    "515",
    "516",
    "517",
    "518",
    "519",
    "560",
    "561",
    "562",
    "563",
    "588",
    "589",
)
CONVERTIBLE_BOND_PREFIXES = ("110", "111", "113", "118", "123", "127", "128")


@dataclass(frozen=True)
class StatementSummary:
    total_rows: int
    total_fields: int
    date_min: str | None
    date_max: str | None
    trade_rows: int
    non_trade_rows: int
    unique_all_codes: int
    unique_trade_codes: int
    order_type_counts: dict[str, int]
    trade_type_row_counts: dict[str, int]
    trade_type_code_counts: dict[str, int]
    unrecognized_trade_rows: int


def clean_cell(value: object) -> str:
    """Normalize cells exported as ="value" while preserving strings."""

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
    """Read a statement file, preferring the sample's GB18030 encoding."""

    last_error: UnicodeDecodeError | None = None
    for encoding in ("gb18030", "utf-8-sig", "utf-8"):
        try:
            return path.read_text(encoding=encoding), encoding
        except UnicodeDecodeError as exc:
            last_error = exc

    if last_error is not None:
        raise last_error

    raise ValueError(f"Could not read file: {path}")


def read_statement(path: str | Path) -> tuple[list[dict[str, str]], list[str], str]:
    """Read a broker statement and return rows, active headers, and encoding."""

    source_path = Path(path)
    text, encoding = read_text_with_fallback(source_path)
    raw_rows = list(csv.reader(text.splitlines(), delimiter="\t"))

    if not raw_rows:
        return [], [], encoding

    max_width = max(len(row) for row in raw_rows)
    headers = [clean_cell(value) for value in raw_rows[0]]
    headers.extend([""] * (max_width - len(headers)))

    body = []
    for row in raw_rows[1:]:
        cleaned = [clean_cell(value) for value in row]
        cleaned.extend([""] * (max_width - len(cleaned)))
        body.append(cleaned)

    active_indices = []
    active_headers = []
    for index, header in enumerate(headers):
        values = [row[index] for row in body]
        if header or any(values):
            active_indices.append(index)
            active_headers.append(header or f"extra_{index + 1}")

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

    validate_required_fields(active_headers)
    return records, active_headers, encoding


def validate_required_fields(headers: Iterable[str]) -> None:
    missing = [field for field in REQUIRED_FIELDS if field not in set(headers)]
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"Missing required statement fields: {joined}")


def is_trade_record(record: dict[str, str]) -> bool:
    return record.get(FIELD_ORDER_TYPE) in {ORDER_BUY, ORDER_SELL}


def classify_security(code: str, name: str) -> str:
    normalized_code = clean_cell(code).zfill(6)
    normalized_name = clean_cell(name)
    upper_name = normalized_name.upper()

    if normalized_code.startswith(CONVERTIBLE_BOND_PREFIXES):
        return SECURITY_CONVERTIBLE_BOND
    if TEXT_CONVERTIBLE_BOND in normalized_name:
        return SECURITY_CONVERTIBLE_BOND

    if normalized_code.startswith(ETF_PREFIXES):
        return SECURITY_ETF
    if "ETF" in upper_name or TEXT_FUND in normalized_name:
        return SECURITY_ETF

    if normalized_code.startswith(STOCK_PREFIXES):
        return SECURITY_STOCK

    return SECURITY_OTHER_OR_UNKNOWN


def classify_record(record: dict[str, str]) -> str:
    return classify_security(
        record.get(FIELD_SECURITY_CODE, ""),
        record.get(FIELD_SECURITY_NAME, ""),
    )


def summarize_statement(records: list[dict[str, str]], headers: list[str]) -> StatementSummary:
    trade_records = [record for record in records if is_trade_record(record)]
    trade_codes = {record.get(FIELD_SECURITY_CODE, "") for record in trade_records}
    all_codes = {record.get(FIELD_SECURITY_CODE, "") for record in records}
    dates = [record.get(FIELD_TRADE_DATE, "") for record in records if record.get(FIELD_TRADE_DATE)]

    order_type_counts = Counter(record.get(FIELD_ORDER_TYPE, "") for record in records)
    trade_type_row_counts = Counter(classify_record(record) for record in trade_records)

    code_to_type = {}
    for record in trade_records:
        code = record.get(FIELD_SECURITY_CODE, "")
        code_to_type.setdefault(code, classify_record(record))
    trade_type_code_counts = Counter(code_to_type.values())

    return StatementSummary(
        total_rows=len(records),
        total_fields=len(headers),
        date_min=min(dates) if dates else None,
        date_max=max(dates) if dates else None,
        trade_rows=len(trade_records),
        non_trade_rows=len(records) - len(trade_records),
        unique_all_codes=len({code for code in all_codes if code}),
        unique_trade_codes=len({code for code in trade_codes if code}),
        order_type_counts=dict(order_type_counts),
        trade_type_row_counts=dict(trade_type_row_counts),
        trade_type_code_counts=dict(trade_type_code_counts),
        unrecognized_trade_rows=trade_type_row_counts.get(SECURITY_OTHER_OR_UNKNOWN, 0),
    )


def to_decimal(value: str) -> Decimal | None:
    try:
        return Decimal(clean_cell(value).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def amount_price_quantity_ratio(record: dict[str, str]) -> Decimal | None:
    price = to_decimal(record.get(FIELD_TRADE_PRICE, ""))
    quantity = to_decimal(record.get(FIELD_TRADE_QUANTITY, ""))
    amount = to_decimal(record.get(FIELD_TRADE_AMOUNT, ""))

    if price is None or quantity is None or amount is None:
        return None
    if price == 0 or quantity == 0:
        return None

    return amount / (price * quantity)


def top_trade_codes(records: list[dict[str, str]], limit: int) -> list[dict[str, object]]:
    grouped: Counter[tuple[str, str, str]] = Counter()

    for record in records:
        if not is_trade_record(record):
            continue

        code = record.get(FIELD_SECURITY_CODE, "")
        name = record.get(FIELD_SECURITY_NAME, "")
        security_type = classify_record(record)
        grouped[(code, name, security_type)] += 1

    return [
        {"code": code, "name": name, "type": security_type, "rows": rows}
        for (code, name, security_type), rows in grouped.most_common(limit)
    ]


def convertible_bond_ratio_by_prefix(records: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    values: dict[str, list[Decimal]] = defaultdict(list)

    for record in records:
        if not is_trade_record(record):
            continue
        if classify_record(record) != SECURITY_CONVERTIBLE_BOND:
            continue

        ratio = amount_price_quantity_ratio(record)
        if ratio is None:
            continue

        code = record.get(FIELD_SECURITY_CODE, "").zfill(6)
        values[code[:3]].append(ratio)

    result = {}
    for prefix, ratios in sorted(values.items()):
        result[prefix] = {
            "count": str(len(ratios)),
            "min": f"{min(ratios):.6f}",
            "median": f"{sorted(ratios)[len(ratios) // 2]:.6f}",
            "max": f"{max(ratios):.6f}",
        }
    return result


def build_report(records: list[dict[str, str]], headers: list[str], encoding: str) -> dict[str, object]:
    return {
        "encoding": encoding,
        "fields": headers,
        "summary": asdict(summarize_statement(records, headers)),
        "top_trade_codes": top_trade_codes(records, limit=20),
        "convertible_bond_ratio_by_prefix": convertible_bond_ratio_by_prefix(records),
    }


def print_text_report(report: dict[str, object]) -> None:
    summary = report["summary"]
    assert isinstance(summary, dict)

    print(f"Encoding: {report['encoding']}")
    print(f"Fields ({len(report['fields'])}): {', '.join(report['fields'])}")
    print(f"Rows: {summary['total_rows']}")
    print(f"Date range: {summary['date_min']} - {summary['date_max']}")
    print(f"Trade rows: {summary['trade_rows']}")
    print(f"Non-trade rows: {summary['non_trade_rows']}")
    print(f"Unique trade codes: {summary['unique_trade_codes']}")
    print()

    print("Order type counts:")
    for name, count in summary["order_type_counts"].items():
        print(f"  {name}: {count}")
    print()

    print("Trade rows by security type:")
    for name, count in summary["trade_type_row_counts"].items():
        print(f"  {name}: {count}")
    print()

    print("Trade codes by security type:")
    for name, count in summary["trade_type_code_counts"].items():
        print(f"  {name}: {count}")
    print()

    print("Top trade codes:")
    for item in report["top_trade_codes"]:
        print(f"  {item['code']} {item['name']} {item['type']}: {item['rows']}")
    print()

    print("Convertible bond amount/(price*quantity) ratios by prefix:")
    for prefix, stats in report["convertible_bond_ratio_by_prefix"].items():
        print(
            f"  {prefix}: count={stats['count']} "
            f"min={stats['min']} median={stats['median']} max={stats['max']}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("statement", type=Path, help="Path to the broker statement file")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    return parser.parse_args()


def configure_output_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main() -> None:
    configure_output_encoding()
    args = parse_args()
    records, headers, encoding = read_statement(args.statement)
    report = build_report(records, headers, encoding)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_text_report(report)


if __name__ == "__main__":
    main()
