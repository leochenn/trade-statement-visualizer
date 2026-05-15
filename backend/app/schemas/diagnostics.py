from pydantic import BaseModel


class DnsDiagnosticItem(BaseModel):
    host: str
    addresses: list[str]
    classification: str
    ok: bool
    message: str
    error_code: str | None = None


class ConnectivityDiagnosticItem(BaseModel):
    provider: str
    url: str
    ok: bool
    status: int | None = None
    message: str
    error_code: str | None = None


class QuoteDiagnosticsResponse(BaseModel):
    dns: list[DnsDiagnosticItem]
    connectivity: list[ConnectivityDiagnosticItem]
