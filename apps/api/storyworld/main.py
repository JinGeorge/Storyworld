"""Public scenario previews and reader history."""
import os
from uuid import UUID

import psycopg
from fastapi import FastAPI, HTTPException

from .alderwick import ROOT, SOURCE, explorer, preview
from .domain import Scenario
from .stories import DEFAULT, scenario

app = FastAPI(title="Storyworld", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/runs/{run}/history")
def recorded(run: UUID) -> dict:
    from .history import history

    url = os.getenv("STORYWORLD_DATABASE_URL")
    if not url:
        raise HTTPException(503, "Run database not configured")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn:
            return history(conn, run)
    except LookupError:
        raise HTTPException(404, "Run unavailable") from None
    except psycopg.OperationalError:
        raise HTTPException(503, "Run database unavailable") from None


@app.get("/api/scenarios", response_model=Scenario)
@app.get("/api/scenarios/{key}", response_model=Scenario)
def setup(key: str = DEFAULT) -> Scenario:
    try:
        return scenario(key)
    except FileNotFoundError:
        raise HTTPException(404, "Unknown story") from None


app.get("/api/experiments/02")(explorer)
