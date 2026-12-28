import asyncio
from datetime import date, timedelta

import psycopg
import pytest

from storyworld.domain import Decision, Intent, PERIODS
from storyworld.runs import monday_view, reconstruct, save
from storyworld.scheduler import advance, StaleTurn


class Writer:
    def __init__(self, key):
        self.key = key
        self.views = []

    async def propose(self, view):
        self.views.append(view)
        return Intent(actor=self.key, place="work", action=f"Attempt by {self.key}")


class Modeller:
    async def resolve(self, state, intents):
        assert len(intents) == 3
        assert {i.place for i in intents} == {"covers", "kirk", "school"}
        assert state["history"][-1]["seq"] == state["seq"] - 1
        if state["seq"] > 22:
            assert state["history"][-1]["outcome"]["facts"] == ["Backstage"]
        return Decision(facts=["Backstage"], caused_by=[state["seq"] - 1],
                        observations={i.actor: [f"Only {i.actor}"] for i in intents})


@pytest.fixture
def cast():
    return {k: Writer(k) for k in ("janet", "janice", "diane")}


def test_week(db, cast):
    run = save(db, reconstruct())
    for n in range(21):
        slot = asyncio.run(advance(db, run, cast, Modeller()))
        assert slot.seq == 22 + n
        assert slot.day == date(2025, 5, 19) + timedelta(days=n // 3)
        assert slot.period == PERIODS[n % 3]
        for key, writer in cast.items():
            view = writer.views[-1]
            assert (view.day, view.period) == (slot.day, slot.period)
            assert len(view.memory) == 9 + n
            for entry in view.memory[9:]:
                assert f"Only {key}" in entry and f"Attempt by {key}" in entry
                assert "Backstage" not in entry
                assert all(other not in entry for other in cast if other != key)
    assert asyncio.run(advance(db, run, cast, Modeller())) is None
    assert len(cast["janet"].views) == 21
    assert len(monday_view(db, run, "janet").memory) == 9
    assert db.execute("SELECT count(*) FROM causes WHERE run_id=%s", (run,)).fetchone() == (21,)


def test_mid_save_failure(db, cast):
    run = save(db, reconstruct())
    db.execute("""ALTER TABLE observations ADD CONSTRAINT reject_last
                  CHECK (seq < 22 OR character_key <> 'janet')""")
    with pytest.raises(psycopg.errors.CheckViolation):
        asyncio.run(advance(db, run, cast, Modeller()))
    assert db.execute("SELECT count(*) FROM causes").fetchone() == (0,)
    assert db.execute("SELECT count(*) FROM observations").fetchone() == (21,)
    db.execute("ALTER TABLE observations DROP CONSTRAINT reject_last")
    assert asyncio.run(advance(db, run, cast, Modeller())).seq == 22


def test_racing_turns(db, cast):
    run = save(db, reconstruct())

    async def race():
        barrier = asyncio.Barrier(6)

        class WaitingWriter(Writer):
            async def propose(self, view):
                await barrier.wait()
                return await super().propose(view)

        async def worker():
            return await advance(db, run, {k: WaitingWriter(k) for k in cast}, Modeller())

        return await asyncio.wait_for(
            asyncio.gather(worker(), worker(), return_exceptions=True), timeout=5)

    results = asyncio.run(race())
    assert sum(isinstance(r, StaleTurn) for r in results) == 1
    assert asyncio.run(advance(db, run, cast, Modeller())).seq == 23


@pytest.mark.parametrize("failure", ["writer", "actor", "place", "missing", "future", "modeller"])
def test_retry(db, cast, failure):
    run = save(db, reconstruct())

    class BrokenWriter(Writer):
        async def propose(self, view):
            raise RuntimeError("Unavailable")

    class BrokenModeller(Modeller):
        async def resolve(self, state, intents):
            if failure == "modeller":
                raise RuntimeError("Unavailable")
            result = await super().resolve(state, intents)
            if failure == "future":
                result.caused_by = [22]
            if failure == "missing":
                del result.observations["janet"]
            return result

    writers = cast.copy()
    if failure == "writer":
        writers["janet"] = BrokenWriter("janet")
    if failure == "actor":
        writers["janet"] = Writer("diane")
    if failure == "place":
        class LostWriter(Writer):
            async def propose(self, view):
                return Intent(actor="janet", place="unknown", action="Walk")
        writers["janet"] = LostWriter("janet")
    error = {"writer": ExceptionGroup, "modeller": RuntimeError}.get(failure, ValueError)
    with pytest.raises(error):
        asyncio.run(advance(db, run, writers, BrokenModeller()))
    assert asyncio.run(advance(db, run, cast, Modeller())).seq == 22
