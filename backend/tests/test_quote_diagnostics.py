from app.quote_adapters.base import QUOTE_ERROR_DNS_PRIVATE_ADDRESS
from app.services.quote_diagnostics import ConnectivityDiagnostic, run_quote_diagnostics


def test_quote_diagnostics_classifies_risky_dns_addresses() -> None:
    host_addresses = {
        "push2his.eastmoney.com": ["127.0.0.1"],
        "finance.sina.com.cn": ["fd00::1"],
        "stock.finance.sina.com.cn": ["8.8.8.8"],
    }

    diagnostics = run_quote_diagnostics(
        resolver=lambda host, _port: [
            (None, None, None, None, (address, 0))
            for address in host_addresses[host]
        ],
        url_opener=_fake_opener,
    )

    by_host = {item.host: item for item in diagnostics.dns}
    assert by_host["push2his.eastmoney.com"].classification == "loopback"
    assert by_host["push2his.eastmoney.com"].error_code == QUOTE_ERROR_DNS_PRIVATE_ADDRESS
    assert by_host["finance.sina.com.cn"].classification == "private"
    assert by_host["stock.finance.sina.com.cn"].classification == "public"
    assert by_host["stock.finance.sina.com.cn"].ok is True


def test_quote_diagnostics_reports_dns_resolution_failure() -> None:
    def failing_resolver(host, port):
        raise OSError("blocked")

    diagnostics = run_quote_diagnostics(
        resolver=failing_resolver,
        url_opener=_fake_opener,
    )

    assert all(item.classification == "failed" for item in diagnostics.dns)
    assert all(item.ok is False for item in diagnostics.dns)


def _fake_opener(url: str, timeout: float) -> ConnectivityDiagnostic:
    return ConnectivityDiagnostic(
        provider="akshare:eastmoney" if "eastmoney" in url else "akshare:sina",
        url=url,
        ok=True,
        status=200,
        message="HTTP 200",
    )
