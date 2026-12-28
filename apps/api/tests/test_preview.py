import json
from shutil import copytree

import pytest
from fastapi.testclient import TestClient

from storyworld.main import SOURCE, app, preview


def test_readonly_preview():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        path = "/api/scenarios/alderwick"
        data = client.get(path).json()
        assert data["through"] == "2025-05-18"
        assert data["start"] == "2025-05-19"
        assert data["status"] == "not_started"
        assert len(data["periods"]) * data["days"] == 21
        assert [c["key"] for c in data["cast"]] == ["janet", "janice", "diane"]
        assert "brief" not in json.dumps(data)
        assert client.post(path).status_code == 405


def test_reject_incomplete_day(tmp_path):
    folder = copytree(SOURCE, tmp_path / "source")
    last = folder / "turns/07.json"
    turn = json.loads(last.read_text(encoding="utf-8"))
    del turn["moves"]["diane"]
    last.write_text(json.dumps(turn), encoding="utf-8")
    with pytest.raises(ValueError, match="Incomplete"):
        preview(folder)


def test_explorer_history():
    with TestClient(app) as client:
        data = client.get("/api/experiments/02").json()
        assert len(data["days"]) == 7
        for day in data["days"]:
            events = day["events"]
            assert len(events) == 3
            assert {e["actor"] for e in events} == set(data["people"])
            assert events == sorted(events, key=lambda e: e["start"])
            assert all(e["learned"] and e["outcome"] and e["thought"] for e in events)
        assert data["days"][0]["events"][0]["place"] == "Kirk Row"
        assert data["days"][2]["events"][0]["reply"]
        assert data["days"][-1]["date"] == "2025-05-18"
