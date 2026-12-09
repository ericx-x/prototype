from collections.abc import Iterator

from sqlalchemy.orm import Session, sessionmaker

from src.db.connection import engine

# One session factory per process; FastAPI hands out a session per request.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Iterator[Session]:
    """Yield a request-scoped session and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
