"""Trusted local entry point for one reviewed turn or one resident's brief."""
import argparse
import asyncio
import os
from pathlib import Path
from uuid import UUID

import psycopg
from pydantic import BaseModel, ConfigDict

from .domain import Decision, Intent, Perception
from .scheduler import StaleTurn, _load, _view, advance


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)
    place: str
    action: str
    outcome: str
    learned: str


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run: UUID
    seq: int
    entries: dict[str, Entry]
    caused_by: list[int]


class Writer:
    def __init__(self, place: str, action: str):
        self.place, self.action = place, action

    async def propose(self, view: Perception):
        return Intent(actor=view.resident.key, place=self.place, action=self.action)


class Resolution:
    def __init__(self, turn: Turn):
        self.turn = turn

    async def resolve(self, state, intents):
        if self.turn.seq != state["seq"]:
            raise StaleTurn("File does not match the next event")
        entries = self.turn.entries
        return Decision(facts=[e.outcome for e in entries.values()], fact_actors=list(entries),
                        observations={k: [e.learned] for k, e in entries.items()},
                        caused_by=self.turn.caused_by)


async def record(conn, run: UUID, turn: Turn):
    if turn.run != run:
        raise ValueError("File belongs to another run")
    writers = {k: Writer(e.place, e.action) for k, e in turn.entries.items()}
    return await advance(conn, run, writers, Resolution(turn))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["brief", "manual"])
    parser.add_argument("run", type=UUID)
    parser.add_argument("value")
    args = parser.parse_args()
    with psycopg.connect(os.environ["STORYWORLD_DATABASE_URL"]) as conn:
        if args.command == "brief":
            initial, _, slot = _load(conn, args.run)
            if slot:
                view = _view(conn, args.run, args.value, initial["history_length"], slot)
                print(view.model_dump_json(indent=2))
        else:
            turn = Turn.model_validate_json(Path(args.value).read_text(encoding="utf-8-sig"))
            slot = asyncio.run(record(conn, args.run, turn))
    if not slot:
        print("Schedule complete.")
    elif args.command == "manual":
        print(f"Saved {slot.day} {slot.period}, event {slot.seq}.")


if __name__ == "__main__":
    main()
