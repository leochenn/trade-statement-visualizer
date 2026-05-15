from fastapi.testclient import TestClient

from app.api import diagnostics as diagnostics_api
from app.main import app
from app.services.quote_diagnostics import (
    ConnectivityDiagnostic,
    DnsDiagnostic,
    QuoteDiagnostics,
)


def test_quote_diagnostics_api_returns_stable_payload(monkeypatch) -> None:
    monkeypatch.setattr(
        diagnostics_api,
        "run_quote_diagnostics",
        lambda: QuoteDiagnostics(
            dns=[
                DnsDiagnostic(
                    host="push2his.eastmoney.com",
                    addresses=["127.0.0.1"],
                    classification="loopback",
                    ok=False,
                    message="DNS risk",
                    error_code="dns_private_address",
                )
            ],
            connectivity=[
                ConnectivityDiagnostic(
                    provider="akshare:eastmoney",
                    url="https://push2his.eastmoney.com/api/qt/stock/kline/get",
                    ok=True,
                    status=200,
                    message="HTTP 200",
                )
            ],
        ),
    )

    response = TestClient(app).get("/api/diagnostics/quotes")

    assert response.status_code == 200
    payload = response.json()
    assert payload["dns"][0]["classification"] == "loopback"
    assert payload["dns"][0]["error_code"] == "dns_private_address"
    assert payload["connectivity"][0]["provider"] == "akshare:eastmoney"
    assert payload["connectivity"][0]["ok"] is True
