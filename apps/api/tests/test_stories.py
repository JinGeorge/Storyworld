import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from storyworld import stories
from storyworld.history import history
from storyworld.main import app
from storyworld.manual import Entry, Turn, record
from storyworld.runs import opening_view, reconstruct, save
from storyworld.scheduler import _load, _view


def test_public_setup():
    with TestClient(app) as client:
        assert client.get("/api/scenarios").json()["key"] == "alderwick"
        setup = client.get("/api/scenarios/relay-test").json()
        assert setup["town"] == "Relay Station"
        assert len(setup["cast"]) == 2
        assert setup["through"] is None
        assert "brief" not in json.dumps(setup) and "antenna" not in json.dumps(setup)
        assert client.get("/api/scenarios/unknown").status_code == 404
    with pytest.raises(FileNotFoundError):
        stories.definition("../alderwick")


def test_invalid_story():
    data = stories.definition("relay-test").model_dump()
    data["residents"]["lee"]["aliases"]["post"] = "missing"
    with pytest.raises(ValueError, match="alias"):
        stories.Story.model_validate(data)


def test_independent_runs(db, tmp_path, monkeypatch):
    relay = save(db, stories.snapshot("relay-test"))
    old = reconstruct()
    for field in ("key", "title", "label", "archive", "days", "periods"):
        del old["state"][field]
    old_run = save(db, stories.snapshot("alderwick"))
    db.execute("UPDATE runs SET initial_state=%s::jsonb WHERE id=%s",
               (json.dumps(old["state"]), old_run))
    monkeypatch.setattr(stories, "STORIES", tmp_path)
    assert _load(db, old_run)[2].seq == 22
    assert history(db, old_run)["town"] == "Alderwick"
    assert len(opening_view(db, old_run, "janet").memory) == 9
    with pytest.raises(LookupError):
        opening_view(db, relay, "janet")
    first = opening_view(db, relay, "lee")
    assert first.period == "afternoon" and len(first.memory) == 2
    assert "spare" not in str(first) and "antenna" not in str(first)
    entries = {k: Entry(place="post", action="Listen", outcome=f"{k} listened", learned=k)
               for k in ("lee", "sam")}
    for seq in range(1, 5):
        turn = Turn(run=relay, seq=seq, entries=entries, caused_by=[])
        slot = asyncio.run(record(db, relay, turn))
        assert slot.seq == seq
        if seq == 1:
            _, _, following = _load(db, relay)
            assert _view(db, relay, "lee", 0, following).memory[-1].endswith("lee")
    assert _load(db, relay)[2] is None
    result = history(db, relay)
    assert result["town"] == "Relay Station"
    assert result["days"][-1]["date"] == "3100-03-01"
    assert {e["place"] for e in result["days"][0]["events"]} == {"Control deck", "Service bay"}
    assert db.execute("SELECT DISTINCT place FROM events WHERE run_id=%s", (relay,)).fetchall() == [("relay-test",)]
    assert _load(db, old_run)[2].seq == 22
