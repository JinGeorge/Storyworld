"""Read-only project preview. No database or model calls at import or startup."""
import json
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI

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


@app.get("/api/scenarios/alderwick")
def alderwick() -> Scenario:
    return preview(SOURCE)
