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
