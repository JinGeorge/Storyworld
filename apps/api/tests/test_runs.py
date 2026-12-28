import json
import os
import subprocess
from shutil import copytree
from uuid import uuid4

import psycopg
import pytest

from storyworld.main import ROOT, SOURCE
from storyworld.runs import monday_view, reconstruct, save


def test_replay():
    snapshot = reconstruct()
    state, events = snapshot["state"], snapshot["events"]
    assert state["through"] == "2025-05-18"
    assert state["start"] == "2025-05-19"
    assert state["last_recorded"]["diane"] == "river"
    assert len(events) == state["history_length"] == 21
    assert sum(len(e["outcome"]["visits"]) for e in events) == 64
    assert events == sorted(events, key=lambda e: (e["day"], e["outcome"]["from"]))
    pending = {(p["status"], p["date"]) for p in state["pending"]}
    assert {("booked", "2025-05-20"), ("conditional", "2025-05-30"),
            ("unbooked", None), ("offered", "2025-05-19")} <= pending
    for event in events:
        assert event["outcome"]["text"] not in event["perception"]


def test_invalid_witness(tmp_path):
    folder = copytree(SOURCE, tmp_path / "source")
    path = folder / "turns/07.json"
    turn = json.loads(path.read_text(encoding="utf8"))
    turn["scenes"][0]["who"].append("diane")
    path.write_text(json.dumps(turn), encoding="utf8")
    with pytest.raises(subprocess.CalledProcessError):
        reconstruct(folder)


@pytest.fixture
def db():
    url = os.getenv("STORYWORLD_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set STORYWORLD_TEST_DATABASE_URL for PostgreSQL tests")
    with psycopg.connect(url) as conn, conn.transaction(force_rollback=True):
        schema = "test_" + uuid4().hex
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET LOCAL search_path TO {schema}")
        sql = (ROOT / "db/001_init.sql").read_text().strip()
        conn.execute(sql.removeprefix("BEGIN;").removesuffix("COMMIT;"))
        yield conn


def test_isolation(db):
    snapshot = reconstruct()
    run = save(db, snapshot)
    snapshot["events"][0]["perception"] = "Other timeline"
    other = save(db, snapshot)
    assert "Other timeline" in monday_view(db, other, "diane").memory
    db.execute("INSERT INTO events VALUES (%s,22,'2025-05-19','morning','janet','king','{}')", (run,))
    db.execute("INSERT INTO observations VALUES (%s,22,'janet','Future')", (run,))
    turns = [json.loads(p.read_text(encoding="utf8")) for p in sorted((SOURCE / "turns").glob("*.json"))]
    for actor, resident in snapshot["state"]["residents"].items():
        view = monday_view(db, run, actor)
        assert str(view.day) == "2025-05-19" and view.period == "morning"
        assert view.memory[1] == resident["brief"]
        assert "Other timeline" not in view.memory and "Future" not in view.memory
        for turn, entry in zip(turns, view.memory[2:], strict=True):
            for key, move in turn["moves"].items():
                assert (move["pov"] in entry) == (key == actor)
            for scene in turn["scenes"]:
                assert (scene["observed"] in entry) == (actor in scene["who"])
            if actor in turn.get("replies", {}):
                assert turn["replies"][actor] in entry
    with pytest.raises(LookupError):
        monday_view(db, run, "unknown")


def test_rollback(db):
    snapshot = reconstruct()
    snapshot["events"][-1]["period"] = "invalid"
    with pytest.raises(psycopg.errors.CheckViolation):
        save(db, snapshot)
    for table in ("runs", "events", "observations"):
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
