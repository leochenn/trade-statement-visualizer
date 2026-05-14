import pytest

from app.services.security_classifier import (
    SECURITY_CONVERTIBLE_BOND,
    SECURITY_ETF,
    SECURITY_OTHER_OR_UNKNOWN,
    SECURITY_STOCK,
    classify_security,
)


@pytest.mark.parametrize(
    ("code", "name", "expected"),
    [
        ("002807", "江阴银行", SECURITY_STOCK),
        ("600015", "华夏银行", SECURITY_STOCK),
        ("300059", "东方财富", SECURITY_STOCK),
        ("510300", "沪深300ETF", SECURITY_ETF),
        ("159842", "券商ETF", SECURITY_ETF),
        ("000000", "测试基金", SECURITY_ETF),
        ("110081", "闻泰转债", SECURITY_CONVERTIBLE_BOND),
        ("123167", "商络转债", SECURITY_CONVERTIBLE_BOND),
        ("000000", "测试转债", SECURITY_CONVERTIBLE_BOND),
        ("070591", "太能发债", SECURITY_OTHER_OR_UNKNOWN),
    ],
)
def test_classify_security(code: str, name: str, expected: str) -> None:
    assert classify_security(code, name) == expected
