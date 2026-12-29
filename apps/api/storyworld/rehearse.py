"""Exercise the next slot with scripted providers and roll back all writes."""
import argparse
import asyncio
import os
from uuid import UUID

import psycopg

from .domain import Decision, Intent
from .runs import initial_state
from .scheduler import advance


class Writer:
    def __init__(self, place):
        self.place = place

    async def propose(self, view):
        return Intent(actor=view.resident.key, place=self.place, action="Observe the surroundings.")


class Modeller:
    async def resolve(self, state, intents):
        return Decision(facts=["Each character observed the surroundings."], caused_by=[],
                        observations={i.actor: ["You observed the surroundings."] for i in intents})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=UUID)
    args = parser.parse_args()
    with psycopg.connect(os.environ["STORYWORLD_DATABASE_URL"]) as conn:
        with conn.transaction(force_rollback=True):
            state = initial_state(conn, args.run)
            default = next(iter(state["places"]))
            writers = {k: Writer(r["aliases"].get("home", default))
                       for k, r in state["residents"].items()}
            slot = asyncio.run(advance(conn, args.run, writers, Modeller()))
        if slot:
            print(f"Rehearsed {slot.day} {slot.period}, event {slot.seq}. Changes rolled back.")
        else:
            print("Schedule complete.")


if __name__ == "__main__":
    main()
