from sqlalchemy import text

from app.db.session import SessionLocal


def test_database_session_can_execute_query() -> None:
    with SessionLocal() as session:
        result = session.execute(text("select 1")).scalar_one()

    assert result == 1
