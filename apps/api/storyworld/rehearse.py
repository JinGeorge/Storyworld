"""Exercise the next slot with scripted providers and roll back all writes."""
import argparse
import asyncio
import os
from uuid import UUID

import psycopg

from .domain import Decision, Intent
from .scheduler import advance


class Writer:
    async def propose(self, view):
        return Intent(actor=view.resident.key, place="home", action="Look out of the window.")


class Modeller:
    async def resolve(self, state, intents):
        return Decision(facts=["Each resident looked outside."], caused_by=[],
                        observations={i.actor: ["You looked outside."] for i in intents})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=UUID)
    args = parser.parse_args()
    writers = {k: Writer() for k in ("janet", "janice", "diane")}
    with psycopg.connect(os.environ["STORYWORLD_DATABASE_URL"]) as conn:
        with conn.transaction(force_rollback=True):
            slot = asyncio.run(advance(conn, args.run, writers, Modeller()))
        if slot:
            print(f"Rehearsed {slot.day} {slot.period}, event {slot.seq}. Changes rolled back.")
        else:
            print("Week complete.")


if __name__ == "__main__":
    main()
