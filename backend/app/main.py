from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database import database_engine
from backend.app.routers import journeys


app = FastAPI(title="Delhi Metro Journey Planner")
app.include_router(journeys.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, str]:
    try:
        with database_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail={"status": "not ready", "database": "unavailable"},
        ) from error

    return {"status": "ready", "database": "ok"}
