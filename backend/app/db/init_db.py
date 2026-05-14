from sqlalchemy.engine import Engine

from app.db.base import Base
from app.db import models  # noqa: F401
from app.db.session import engine


def init_db(bind: Engine | None = None) -> None:
    Base.metadata.create_all(bind=bind or engine)
