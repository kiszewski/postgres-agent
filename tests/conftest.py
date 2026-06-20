"""Shared pytest fixtures. DB tests need no LLM API key."""

import os

import pytest

from postgres_agent.config import Settings
from postgres_agent.db import verify_connection

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://test:test@localhost:5499/testdb",
)


@pytest.fixture(scope="session")
def db_settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url=TEST_DATABASE_URL,
        pgschema="public",
    )


@pytest.fixture(scope="session", autouse=True)
def require_test_postgres(db_settings: Settings):
    try:
        verify_connection(db_settings)
    except Exception as exc:
        pytest.skip(
            f"Test Postgres not available at {TEST_DATABASE_URL}: {exc}. "
            "Run ./scripts/test_db_up.sh first."
        )


@pytest.fixture(scope="session")
def seed_test_data(db_settings: Settings):
    from postgres_agent.db import get_connection

    with get_connection(db_settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS artists (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL
                )
                """
            )
            cur.execute("DELETE FROM artists")
            cur.execute(
                "INSERT INTO artists (name) VALUES ('Alice'), ('Bob'), ('Carol')"
            )
        conn.commit()
    yield
