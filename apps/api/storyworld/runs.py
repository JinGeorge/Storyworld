"""Store and verify independent story runs."""
import argparse
import os
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from .domain import Character, Perception
from .stories import DEFAULT, restore, snapshot as load_snapshot
from .alderwick import reconstruct  # Compatibility for callers of the original importer.


def initial_state(conn, run_id: UUID) -> dict:
    row = conn.execute("SELECT world_key, initial_state FROM runs WHERE id=%s", (run_id,)).fetchone()
    if not row:
        raise LookupError("Unknown run")
    return restore(*row)


def save(conn: psycopg.Connection, snapshot: dict) -> UUID:
    state = snapshot["state"]
    if state["history_length"] != len(snapshot["events"]):
        raise ValueError("Incomplete source history")
    run_id = uuid4()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            "INSERT INTO runs (id, world_key, initial_state) VALUES (%s, %s, %s)",
            (run_id, state["key"], Jsonb(state)),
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


def opening_view(conn: psycopg.Connection, run_id: UUID, actor: str) -> Perception:
    state = initial_state(conn, run_id)
    resident = state["residents"].get(actor)
    if not resident:
        raise LookupError("Unknown character")
    history = conn.execute(
        """SELECT o.perception FROM events e LEFT JOIN observations o
           ON o.run_id=e.run_id AND o.seq=e.seq AND o.character_key=e.actor
           WHERE e.run_id=%s AND e.actor=%s AND e.seq<=%s ORDER BY e.seq""",
        (run_id, actor, state["history_length"]),
    ).fetchall()
    if any(entry is None for entry, in history):
        raise ValueError("Incomplete opening memory")
    return Perception(
        resident=Character.model_validate(resident), day=state["start"], period=state["periods"][0],
        memory=(state["setting"], resident["brief"], *(entry for entry, in history)),
    )


monday_view = opening_view  # Original public name.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=UUID, help="Check an existing run without creating one")
    parser.add_argument("--story", default=DEFAULT)
    args = parser.parse_args()
    snapshot = None if args.verify else load_snapshot(args.story)
    with psycopg.connect(os.environ.get("STORYWORLD_DATABASE_URL", "")) as conn:
        run_id = args.verify or save(conn, snapshot)
        for actor in initial_state(conn, run_id)["residents"]:
            view = opening_view(conn, run_id, actor)
            print(actor, view.day, view.period)
    print("Run", run_id)


if __name__ == "__main__":
    main()
