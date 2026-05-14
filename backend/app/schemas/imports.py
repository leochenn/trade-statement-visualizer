from pydantic import BaseModel


class ImportResponse(BaseModel):
    batch_id: int
    file_name: str
    total_rows: int
    inserted_rows: int
    skipped_rows: int
    trade_rows: int
    recognized_symbols: int
    unrecognized_rows: int
