from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from src.db.connection import engine
from src.routes.auth_router import router as auth_router
from src.routes.users_router import router as users_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Fail fast if the database is unreachable, then release the pool on exit."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    yield
    engine.dispose()


app = FastAPI(title="Prototype Auth", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(users_router)
