from app.services.statement_parser import FIELD_SECURITY_CODE, FIELD_SECURITY_NAME


SECURITY_STOCK = "stock"
SECURITY_ETF = "etf"
SECURITY_CONVERTIBLE_BOND = "convertible_bond"
SECURITY_OTHER_OR_UNKNOWN = "other_or_unknown"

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


def classify_security(code: str, name: str) -> str:
    normalized_code = code.strip().zfill(6)
    normalized_name = name.strip()
    upper_name = normalized_name.upper()

    if normalized_code.startswith(CONVERTIBLE_BOND_PREFIXES):
        return SECURITY_CONVERTIBLE_BOND
    if "转债" in normalized_name:
        return SECURITY_CONVERTIBLE_BOND

    if normalized_code.startswith(ETF_PREFIXES):
        return SECURITY_ETF
    if "ETF" in upper_name or "基金" in normalized_name:
        return SECURITY_ETF

    if normalized_code.startswith(STOCK_PREFIXES):
        return SECURITY_STOCK

    return SECURITY_OTHER_OR_UNKNOWN


def classify_record(record: dict[str, str]) -> str:
    return classify_security(
        record.get(FIELD_SECURITY_CODE, ""),
        record.get(FIELD_SECURITY_NAME, ""),
    )
