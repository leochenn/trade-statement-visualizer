from fastapi import APIRouter

from app.schemas.diagnostics import (
    ConnectivityDiagnosticItem,
    DnsDiagnosticItem,
    QuoteDiagnosticsResponse,
)
from app.services.quote_diagnostics import run_quote_diagnostics


router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


@router.get("/quotes", response_model=QuoteDiagnosticsResponse)
def get_quote_diagnostics() -> QuoteDiagnosticsResponse:
    diagnostics = run_quote_diagnostics()
    return QuoteDiagnosticsResponse(
        dns=[DnsDiagnosticItem(**item.__dict__) for item in diagnostics.dns],
        connectivity=[
            ConnectivityDiagnosticItem(**item.__dict__)
            for item in diagnostics.connectivity
        ],
    )
