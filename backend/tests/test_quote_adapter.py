from app.quote_adapters.akshare_adapter import AkShareQuoteAdapter, infer_market_prefix
from app.quote_adapters.base import (
    QUOTE_ERROR_NETWORK_UNREACHABLE,
    QUOTE_ERROR_UNSUPPORTED_SECURITY_TYPE,
    QuoteFetchError,
)


def test_infer_market_prefix_for_supported_a_share_codes() -> None:
    assert infer_market_prefix("002807") == "sz"
    assert infer_market_prefix("300750") == "sz"
    assert infer_market_prefix("510300") == "sh"
    assert infer_market_prefix("600519") == "sh"
    assert infer_market_prefix("123167") == "sz"
    assert infer_market_prefix("113542") == "sh"


def test_akshare_adapter_normalizes_stock_frame() -> None:
    fake_ak = _FakeAk(
        [
            {
                "日期": "2024-03-05",
                "开盘": "3.90",
                "最高": "3.99",
                "最低": "3.88",
                "收盘": "3.95",
                "成交量": "10000",
                "成交额": "39500.00",
            },
            {
                "日期": "2024-04-01",
                "开盘": "4.00",
                "最高": "4.10",
                "最低": "3.98",
                "收盘": "4.02",
            },
        ]
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "002807",
        "stock",
        "20240301",
        "20240331",
    )
    quotes = result.quotes

    assert result.source == "akshare:eastmoney"
    assert fake_ak.stock_calls == [
        {
            "symbol": "002807",
            "period": "daily",
            "start_date": "20240301",
            "end_date": "20240331",
            "adjust": "",
        }
    ]
    assert len(quotes) == 1
    assert quotes[0].date == "20240305"
    assert quotes[0].open == "3.90"
    assert quotes[0].volume == "10000"


def test_akshare_adapter_uses_prefixed_convertible_bond_symbol() -> None:
    fake_ak = _FakeAk(
        [
            {
                "date": "2024-03-05",
                "open": "128.1",
                "high": "129.2",
                "low": "127.5",
                "close": "128.4",
            }
        ]
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "123167",
        "convertible_bond",
        "20240301",
        "20240331",
    )
    quotes = result.quotes

    assert result.source == "akshare:sina"
    assert fake_ak.bond_calls == ["sz123167"]
    assert quotes[0].date == "20240305"
    assert quotes[0].close == "128.4"


def test_akshare_adapter_falls_back_to_sina_for_stock_when_eastmoney_fails() -> None:
    fake_ak = _FallbackFakeAk(
        [
            {
                "date": "2025-12-23",
                "open": "6.83",
                "high": "6.88",
                "low": "6.82",
                "close": "6.83",
                "volume": "32971868",
                "amount": "225831348",
            },
            {
                "date": "2026-06-01",
                "open": "6.90",
                "high": "7.00",
                "low": "6.80",
                "close": "6.95",
            },
        ],
        fail_stock_hist=True,
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "600015",
        "stock",
        "20251223",
        "20260515",
    )
    quotes = result.quotes

    assert result.source == "akshare:sina"
    assert fake_ak.stock_calls == [
        {
            "symbol": "600015",
            "period": "daily",
            "start_date": "20251223",
            "end_date": "20260515",
            "adjust": "",
        }
    ]
    assert fake_ak.stock_daily_calls == [
        {
            "symbol": "sh600015",
            "start_date": "20251223",
            "end_date": "20260515",
            "adjust": "",
        }
    ]
    assert len(quotes) == 1
    assert quotes[0].date == "20251223"
    assert quotes[0].open == "6.83"
    assert quotes[0].amount == "225831348"


def test_akshare_adapter_falls_back_to_sina_for_etf_when_eastmoney_fails() -> None:
    fake_ak = _FallbackFakeAk(
        [
            {
                "date": "2024-03-05",
                "open": "3.90",
                "high": "3.99",
                "low": "3.88",
                "close": "3.95",
                "volume": "10000",
                "amount": "39500",
            }
        ],
        fail_etf_hist=True,
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "510300",
        "etf",
        "20240301",
        "20240331",
    )
    quotes = result.quotes

    assert result.source == "akshare:sina"
    assert fake_ak.etf_calls == [
        {
            "symbol": "510300",
            "period": "daily",
            "start_date": "20240301",
            "end_date": "20240331",
            "adjust": "",
        }
    ]
    assert fake_ak.etf_sina_calls == ["sh510300"]
    assert len(quotes) == 1
    assert quotes[0].date == "20240305"
    assert quotes[0].close == "3.95"


def test_akshare_adapter_falls_back_to_sina_for_stock_when_eastmoney_returns_empty() -> None:
    fake_ak = _FallbackFakeAk(
        [
            {
                "date": "2025-12-23",
                "open": "6.83",
                "high": "6.88",
                "low": "6.82",
                "close": "6.83",
            }
        ],
        empty_stock_hist=True,
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "600015",
        "stock",
        "20251223",
        "20260515",
    )

    assert result.source == "akshare:sina"
    assert fake_ak.stock_daily_calls[0]["symbol"] == "sh600015"
    assert [quote.date for quote in result.quotes] == ["20251223"]


def test_akshare_adapter_falls_back_to_sina_for_etf_when_eastmoney_returns_empty() -> None:
    fake_ak = _FallbackFakeAk(
        [
            {
                "date": "2024-03-05",
                "open": "3.90",
                "high": "3.99",
                "low": "3.88",
                "close": "3.95",
            }
        ],
        empty_etf_hist=True,
    )

    result = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "510300",
        "etf",
        "20240301",
        "20240331",
    )

    assert result.source == "akshare:sina"
    assert fake_ak.etf_sina_calls == ["sh510300"]
    assert [quote.date for quote in result.quotes] == ["20240305"]


def test_akshare_adapter_raises_structured_error_for_unsupported_type() -> None:
    fake_ak = _FakeAk([])

    try:
        AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
            "002807",
            "future",
            "20240301",
            "20240331",
        )
    except QuoteFetchError as caught:
        assert caught.code == QUOTE_ERROR_UNSUPPORTED_SECURITY_TYPE
    else:
        raise AssertionError("expected QuoteFetchError")


def test_akshare_adapter_classifies_convertible_bond_network_failure() -> None:
    fake_ak = _BondFailureFakeAk([])

    try:
        AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
            "123167",
            "convertible_bond",
            "20240301",
            "20240331",
        )
    except QuoteFetchError as caught:
        assert caught.code == QUOTE_ERROR_NETWORK_UNREACHABLE
        assert caught.provider == "akshare:sina"
    else:
        raise AssertionError("expected QuoteFetchError")


class _FakeFrame:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self.rows = rows
        self.empty = not rows

    def to_dict(self, orient: str) -> list[dict[str, str]]:
        assert orient == "records"
        return self.rows


class _FakeAk:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self.rows = rows
        self.stock_calls: list[dict[str, str]] = []
        self.bond_calls: list[str] = []

    def stock_zh_a_hist(self, **kwargs):
        self.stock_calls.append(kwargs)
        return _FakeFrame(self.rows)

    def fund_etf_hist_em(self, **kwargs):
        return _FakeFrame(self.rows)

    def bond_zh_hs_cov_daily(self, symbol: str):
        self.bond_calls.append(symbol)
        return _FakeFrame(self.rows)


class _FallbackFakeAk(_FakeAk):
    def __init__(
        self,
        rows: list[dict[str, str]],
        *,
        fail_stock_hist: bool = False,
        fail_etf_hist: bool = False,
        empty_stock_hist: bool = False,
        empty_etf_hist: bool = False,
    ) -> None:
        super().__init__(rows)
        self.fail_stock_hist = fail_stock_hist
        self.fail_etf_hist = fail_etf_hist
        self.empty_stock_hist = empty_stock_hist
        self.empty_etf_hist = empty_etf_hist
        self.stock_daily_calls: list[dict[str, str]] = []
        self.etf_calls: list[dict[str, str]] = []
        self.etf_sina_calls: list[str] = []

    def stock_zh_a_hist(self, **kwargs):
        self.stock_calls.append(kwargs)
        if self.fail_stock_hist:
            raise ConnectionError("eastmoney unavailable")
        if self.empty_stock_hist:
            return _FakeFrame([])
        return _FakeFrame(self.rows)

    def stock_zh_a_daily(self, **kwargs):
        self.stock_daily_calls.append(kwargs)
        return _FakeFrame(self.rows)

    def fund_etf_hist_em(self, **kwargs):
        self.etf_calls.append(kwargs)
        if self.fail_etf_hist:
            raise ConnectionError("eastmoney unavailable")
        if self.empty_etf_hist:
            return _FakeFrame([])
        return _FakeFrame(self.rows)

    def fund_etf_hist_sina(self, symbol: str):
        self.etf_sina_calls.append(symbol)
        return _FakeFrame(self.rows)


class _BondFailureFakeAk(_FakeAk):
    def bond_zh_hs_cov_daily(self, symbol: str):
        self.bond_calls.append(symbol)
        raise ConnectionError("sina unavailable")
