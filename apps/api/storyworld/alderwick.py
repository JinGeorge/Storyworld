"""Legacy archive and continuation rules for Alderwick."""
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

from .domain import Character, Scenario, PERIODS

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "alderwick"
KEY = "alderwick"
METADATA = dict(key=KEY, title="Alderwick", label="Experiment 03", days=7,
                periods=list(PERIODS), archive="Experiment 02")


def reconstruct(folder: Path = SOURCE) -> dict:
    result = subprocess.run(
        ["node", ROOT / "snapshot.js", folder], stdout=subprocess.PIPE, check=True
    )
    snapshot = json.loads(result.stdout)
    snapshot["state"].update(METADATA)
    return snapshot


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
        town=METADATA["title"], key=KEY, label=METADATA["label"],
        days=METADATA["days"], periods=PERIODS,
        source="Experiment 02",
        through=through,
        start=through + timedelta(days=1),
        cast=[Character(key=k, name=v["name"], role=v["role"])
              for k, v in world["writers"].items()],
        places=world["places"],
    )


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
    return {"label": scenario.source, "town": scenario.town, "days": days, "people": {
        c.key: {"name": c.name, "role": c.role, "bio": world["writers"][c.key]["brief"]}
        for c in scenario.cast
    }}
