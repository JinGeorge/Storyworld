import asyncio
from uuid import uuid4

import pytest

from storyworld.history import history
from storyworld.manual import Entry, Turn, record
from storyworld.runs import reconstruct, save
from storyworld.scheduler import StaleTurn, _load, _view


def test_manual_day(db):
    run = save(db, reconstruct())
    entries = {k: Entry(place="home", action=f"Try {k}", outcome=f"Scene {k}", learned=f"Only {k}")
               for k in ("janet", "janice", "diane")}
    assert history(db, run)["days"] == []
    turn = Turn(run=run, seq=22, entries=entries, caused_by=[19])
    with pytest.raises(ValueError, match="another run"):
        asyncio.run(record(db, uuid4(), turn))
    for seq in range(22, 25):
        turn.seq = seq
        asyncio.run(record(db, run, turn))
        with pytest.raises(StaleTurn):
            asyncio.run(record(db, run, turn))
    periods = history(db, run)["days"]
    assert [p["period"] for p in periods] == ["Morning", "Afternoon", "Evening"]
    for period in periods:
        for scene in period["events"]:
            actor = scene["actor"]
            assert scene["outcome"] == f"Scene {actor}"
            assert scene["learned"] == f"Only {actor}"
    initial, _, slot = _load(db, run)
    assert (str(slot.day), slot.period) == ("2025-05-20", "morning")
    for actor in entries:
        memory = _view(db, run, actor, initial["history_length"], slot).memory
        assert all(m.endswith(f"Only {actor}") for m in memory[-3:])
