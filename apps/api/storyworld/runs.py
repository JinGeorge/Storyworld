"""Create and read an immutable Monday baseline. No public writer endpoints."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from .domain import Character, Perception
from .main import ROOT, SOURCE


def reconstruct(folder: Path = SOURCE) -> dict:
    result = subprocess.run(
        ["node", ROOT / "snapshot.js", folder], stdout=subprocess.PIPE, check=True
    )
    return json.loads(result.stdout)


def save(conn: psycopg.Connection, snapshot: dict) -> UUID:
    run_id = uuid4()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            "INSERT INTO runs (id, world_key, initial_state) VALUES (%s, 'alderwick', %s)",
            (run_id, Jsonb(snapshot["state"])),
        )
        for seq, event in enumerate(snapshot["events"], 1):
            cur.execute(
                """INSERT INTO events (run_id, seq, story_date, period, actor, place, outcome)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (run_id, seq, event["day"], event["period"], event["actor"],
                 event["place"], Jsonb(event["outcome"])),
            )
            cur.execute(
                """INSERT INTO observations (run_id, seq, character_key, perception)
                   VALUES (%s, %s, %s, %s)""",
                (run_id, seq, event["actor"], event["perception"]),
            )
    return run_id


def monday_view(conn: psycopg.Connection, run_id: UUID, actor: str) -> Perception:
    row = conn.execute(
        """SELECT initial_state->'residents'->(%s::text), initial_state->>'start',
                  initial_state->>'setting', (initial_state->>'history_length')::int
           FROM runs WHERE id = %s AND world_key = 'alderwick'""",
        (actor, run_id),
    ).fetchone()
    if not row or not row[0]:
        raise LookupError("Unknown run or resident")
    resident, day, setting, limit = row
    history = conn.execute(
        """SELECT perception FROM observations
           WHERE run_id = %s AND character_key = %s AND seq <= %s ORDER BY seq""",
        (run_id, actor, limit),
    ).fetchall()
    if len(history) != 7:
        raise ValueError("Incomplete opening memory")
    return Perception(
        resident=Character.model_validate(resident), day=day, period="morning",
        memory=(setting, resident["brief"], *(entry for entry, in history)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=UUID, help="Check an existing run without creating one")
    args = parser.parse_args()
    snapshot = None if args.verify else reconstruct()
    with psycopg.connect(os.environ.get("STORYWORLD_DATABASE_URL", "")) as conn:
        run_id = args.verify or save(conn, snapshot)
        for actor in ("janet", "janice", "diane"):
            view = monday_view(conn, run_id, actor)
            print(actor, view.day, view.period)
    print("Run", run_id)


if __name__ == "__main__":
    main()
