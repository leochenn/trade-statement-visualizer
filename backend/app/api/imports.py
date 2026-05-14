from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.imports import ImportResponse
from app.services.import_service import ImportService
from app.services.statement_parser import StatementParseError
from app.services.trade_record_normalizer import TradeRecordNormalizeError


router = APIRouter(prefix="/imports", tags=["imports"])


@router.post("", response_model=ImportResponse)
async def import_statement(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ImportResponse:
    suffix = Path(file.filename or "").suffix
    temp_path = None

    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = Path(temp_file.name)
            while chunk := await file.read(1024 * 1024):
                temp_file.write(chunk)

        result = ImportService(db).import_statement(
            temp_path,
            file.filename or "statement",
        )
        return ImportResponse(**result.__dict__)
    except (StatementParseError, TradeRecordNormalizeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await file.close()
        if temp_path and temp_path.exists():
            temp_path.unlink()
