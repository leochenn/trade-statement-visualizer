from app.quote_adapters.akshare_adapter import AkShareQuoteAdapter, infer_market_prefix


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

    quotes = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "002807",
        "stock",
        "20240301",
        "20240331",
    )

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

    quotes = AkShareQuoteAdapter(fake_ak).fetch_daily_quotes(
        "123167",
        "convertible_bond",
        "20240301",
        "20240331",
    )

    assert fake_ak.bond_calls == ["sz123167"]
    assert quotes[0].date == "20240305"
    assert quotes[0].close == "128.4"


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
