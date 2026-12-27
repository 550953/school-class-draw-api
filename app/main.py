from contextlib import asynccontextmanager
import logging

import psycopg
from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from psycopg_pool import ConnectionPool, PoolTimeout

from app.auth import require_api_key
from app.config import load_auth_config, get_required_env


EXPECTED_SEQ_VERSION = "seq-2026-12-05-d2c3705c"
logger = logging.getLogger(__name__)


class DrawRequest(BaseModel):
    n: int = Field(default=1, ge=1, le=10)


class DrawItem(BaseModel):
    draw_no: int
    lap: int
    class_no: int = Field(ge=8, le=11)
    institution_id: int
    full_name: str
    short_name: str | None = None
    region: str
    municipality: str | None = None
    locality: str
    address: str
    # Новые поля для формы 1 (город из списка 1100)
    olympiad_city_id: int | None = None
    olympiad_city: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.auth_config = load_auth_config()
    database_url = get_required_env("DATABASE_URL")
    pool = ConnectionPool(
        conninfo=database_url,
        min_size=0,
        max_size=2,
        kwargs={"autocommit": True, "connect_timeout": 5},
        open=False,
    )
    try:
        pool.open()
        with pool.connection() as connection:
            result = connection.execute("SELECT edu.audit()").fetchone()
        audit = result[0] if result else None
        if (
            not isinstance(audit, dict)
            or audit.get("ok") is not True
            or audit.get("version") != EXPECTED_SEQ_VERSION
        ):
            raise RuntimeError("Database audit or sequence version check failed")
    except Exception as exc:
        pool.close()
        logger.error(
            "Database startup check failed (error=%s, sqlstate=%s)",
            type(exc).__name__,
            getattr(exc, "sqlstate", None),
        )
        raise RuntimeError("Database startup verification failed") from None

    app.state.db_pool = pool
    try:
        yield
    finally:
        pool.close()


app = FastAPI(
    title="Edu Draw API",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

public_router = APIRouter()
# Add all non-health endpoints to this router so they require X-API-Key.
protected_router = APIRouter(dependencies=[Depends(require_api_key)])


@public_router.get("/health")
def health() -> dict[str, str]:
    """Public health check used by the hosting platform."""
    return {"status": "ok"}


@protected_router.post("/draw", response_model=list[DrawItem])
def draw(
    request: Request,
    payload: DrawRequest = Body(default=DrawRequest()),
) -> list[DrawItem]:
    try:
        with request.app.state.db_pool.connection() as connection:
            rows = connection.execute("SELECT * FROM edu.draw(%s)", (payload.n,)).fetchall()
    except (psycopg.Error, PoolTimeout) as exc:
        logger.error(
            "Database draw failed (error=%s, sqlstate=%s)",
            type(exc).__name__,
            getattr(exc, "sqlstate", None),
        )
        raise HTTPException(status_code=503, detail="temporarily unavailable") from None

    return [
        DrawItem(
            draw_no=row[0],
            lap=row[1],
            class_no=row[3],
            institution_id=row[4],
            full_name=row[5],
            short_name=row[6],
            region=row[7],
            municipality=row[8],
            locality=row[9],
            address=row[10],
            olympiad_city_id=row[11] if len(row) > 11 else None,
            olympiad_city=row[12] if len(row) > 12 else None,
        )
        for row in rows
    ]


app.include_router(public_router)
app.include_router(protected_router)
