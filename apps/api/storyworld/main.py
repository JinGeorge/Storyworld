"""Read-only project preview. No database or model calls at import or startup."""
import json
import os
from uuid import UUID
from datetime import date, timedelta
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException

from .domain import Character, Scenario

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "alderwick"
app = FastAPI(title="Storyworld", version="0.1.0")


def preview(folder: Path) -> Scenario:
    world = json.loads((folder / "world.json").read_text(encoding="utf-8"))
    dates = world["clock"][:-1]
    if len(dates) != 7 or len(world["writers"]) != 3:
        raise ValueError("Expected seven days and three residents")
    for index, day in enumerate(dates, start=1):
        path = folder / "turns" / f"{index:02}.json"
        turn = json.loads(path.read_text(encoding="utf-8"))
        if turn["time"] != day or set(turn["moves"]) != set(world["writers"]):
            raise ValueError(f"Incomplete source day {index}")
    through = date.fromisoformat(dates[-1])
    return Scenario(
        town="Alderwick",
        source="Experiment 02",
        through=through,
        start=through + timedelta(days=1),
        cast=[Character(key=k, name=v["name"], role=v["role"])
              for k, v in world["writers"].items()],
        places=world["places"],
    )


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


@app.get("/api/scenarios/alderwick")
def alderwick() -> Scenario:
    return preview(SOURCE)


@app.get("/api/experiments/02")
def explorer() -> dict:
    """Reader-only history. Never pass this aggregate to a character writer."""
    scenario = preview(SOURCE)
    world = json.loads((SOURCE / "world.json").read_text(encoding="utf-8"))
    days = []
    for i in range(scenario.days):
        turn = json.loads((SOURCE / "turns" / f"{i+1:02}.json").read_text(encoding="utf-8"))
        events = []
        for key, move in turn["moves"].items():
            address = world["writers"][key]["aliases"].get(move["to"], move["to"])
            scene, = (s for s in turn["scenes"] if s["at"] == address and key in s["who"])
            events.append({
                "actor": key, "place": scenario.places[address],
                "start": move["from"], "end": move["until"],
                "action": move["attempt"], "thought": move["pov"],
                "outcome": scene["text"], "learned": scene["observed"],
                "reply": turn.get("replies", {}).get(key),
            })
        days.append({"date": turn["time"], "weather": world["weather"][i],
                     "events": sorted(events, key=lambda e: e["start"])})
    return {"town": scenario.town, "days": days, "people": {
        c.key: {"name": c.name, "role": c.role, "bio": world["writers"][c.key]["brief"]}
        for c in scenario.cast
    }}
