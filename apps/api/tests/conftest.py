import os
from uuid import uuid4

import psycopg
import pytest

from storyworld.main import ROOT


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
