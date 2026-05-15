from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.quote_adapters.base import (
    QUOTE_ERROR_DNS_PRIVATE_ADDRESS,
    QUOTE_ERROR_NETWORK_UNREACHABLE,
    QUOTE_ERROR_PROVIDER_TIMEOUT,
    QUOTE_ERROR_PROVIDER_UNAVAILABLE,
)


QUOTE_DNS_HOSTS = (
    "push2his.eastmoney.com",
    "finance.sina.com.cn",
    "stock.finance.sina.com.cn",
)
QUOTE_CONNECTIVITY_TARGETS = (
    ("akshare:eastmoney", "https://push2his.eastmoney.com/api/qt/stock/kline/get"),
    ("akshare:sina", "https://finance.sina.com.cn/"),
    ("akshare:sina", "https://stock.finance.sina.com.cn/"),
)
DEFAULT_TIMEOUT_SECONDS = 3.0


@dataclass(frozen=True)
class DnsDiagnostic:
    host: str
    addresses: list[str]
    classification: str
    ok: bool
    message: str
    error_code: str | None = None


@dataclass(frozen=True)
class ConnectivityDiagnostic:
    provider: str
    url: str
    ok: bool
    status: int | None
    message: str
    error_code: str | None = None


@dataclass(frozen=True)
class QuoteDiagnostics:
    dns: list[DnsDiagnostic]
    connectivity: list[ConnectivityDiagnostic]


Resolver = Callable[..., list[tuple[Any, Any, Any, Any, tuple[Any, ...]]]]
UrlOpener = Callable[[str, float], ConnectivityDiagnostic]


def run_quote_diagnostics(
    *,
    resolver: Resolver = socket.getaddrinfo,
    url_opener: UrlOpener | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> QuoteDiagnostics:
    opener = url_opener or _probe_url
    return QuoteDiagnostics(
        dns=[_diagnose_host(host, resolver) for host in QUOTE_DNS_HOSTS],
        connectivity=[
            opener(url, timeout)
            for _provider, url in QUOTE_CONNECTIVITY_TARGETS
        ],
    )


def _diagnose_host(host: str, resolver: Resolver) -> DnsDiagnostic:
    try:
        results = resolver(host, None)
    except OSError as caught:
        return DnsDiagnostic(
            host=host,
            addresses=[],
            classification="failed",
            ok=False,
            message=f"DNS 解析失败：{caught}",
            error_code=QUOTE_ERROR_NETWORK_UNREACHABLE,
        )

    addresses = sorted(
        {
            str(result[4][0])
            for result in results
            if len(result) >= 5 and result[4]
        }
    )
    classification = _classify_addresses(addresses)
    if classification == "public":
        return DnsDiagnostic(
            host=host,
            addresses=addresses,
            classification=classification,
            ok=True,
            message="DNS 解析到公网地址。",
        )

    if classification == "failed":
        return DnsDiagnostic(
            host=host,
            addresses=addresses,
            classification=classification,
            ok=False,
            message="DNS 没有返回可用地址。",
            error_code=QUOTE_ERROR_NETWORK_UNREACHABLE,
        )

    return DnsDiagnostic(
        host=host,
        addresses=addresses,
        classification=classification,
        ok=False,
        message="DNS 解析到了本机、私有或链路本地地址，可能被 hosts、代理或安全软件拦截。",
        error_code=QUOTE_ERROR_DNS_PRIVATE_ADDRESS,
    )


def _classify_addresses(addresses: list[str]) -> str:
    if not addresses:
        return "failed"

    classifications = [_classify_address(address) for address in addresses]
    for risk in ("loopback", "link_local", "private"):
        if risk in classifications:
            return risk
    return "public"


def _classify_address(address: str) -> str:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "failed"
    if ip.is_loopback:
        return "loopback"
    if ip.is_link_local:
        return "link_local"
    if ip.is_private:
        return "private"
    return "public"


def _probe_url(url: str, timeout: float) -> ConnectivityDiagnostic:
    provider = _provider_for_url(url)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "trade-statement-visualizer/0.1"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.getcode()
    except urllib.error.HTTPError as caught:
        status = caught.code
        return ConnectivityDiagnostic(
            provider=provider,
            url=url,
            ok=status < 500,
            status=status,
            message=f"HTTP {status}",
            error_code=None if status < 500 else QUOTE_ERROR_PROVIDER_UNAVAILABLE,
        )
    except TimeoutError:
        return ConnectivityDiagnostic(
            provider=provider,
            url=url,
            ok=False,
            status=None,
            message="请求超时。",
            error_code=QUOTE_ERROR_PROVIDER_TIMEOUT,
        )
    except urllib.error.URLError as caught:
        reason = caught.reason
        if isinstance(reason, TimeoutError):
            return ConnectivityDiagnostic(
                provider=provider,
                url=url,
                ok=False,
                status=None,
                message="请求超时。",
                error_code=QUOTE_ERROR_PROVIDER_TIMEOUT,
            )
        return ConnectivityDiagnostic(
            provider=provider,
            url=url,
            ok=False,
            status=None,
            message=f"连接失败：{reason}",
            error_code=QUOTE_ERROR_NETWORK_UNREACHABLE,
        )
    except OSError as caught:
        return ConnectivityDiagnostic(
            provider=provider,
            url=url,
            ok=False,
            status=None,
            message=f"连接失败：{caught}",
            error_code=QUOTE_ERROR_NETWORK_UNREACHABLE,
        )

    return ConnectivityDiagnostic(
        provider=provider,
        url=url,
        ok=status < 500,
        status=status,
        message=f"HTTP {status}",
        error_code=None if status < 500 else QUOTE_ERROR_PROVIDER_UNAVAILABLE,
    )


def _provider_for_url(url: str) -> str:
    if "eastmoney.com" in url:
        return "akshare:eastmoney"
    if "sina.com.cn" in url:
        return "akshare:sina"
    return "unknown"
