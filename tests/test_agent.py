"""Agent tests — require GOOGLE_API_KEY; skipped when not set."""

import os

import pytest

from postgres_agent.agent import build_agent
from postgres_agent.config import Settings

pytestmark = pytest.mark.skipif(
    not os.environ.get("GOOGLE_API_KEY"),
    reason="Set GOOGLE_API_KEY to run live agent tests",
)


@pytest.fixture
def agent_settings(db_settings) -> Settings:
    return Settings(
        _env_file=None,
        database_url=db_settings.database_url,
        pgschema="public",
        google_api_key=os.environ["GOOGLE_API_KEY"],
        google_model=os.environ.get("GOOGLE_MODEL", "gemma-4-31b-it"),
    )


@pytest.mark.usefixtures("seed_test_data")
def test_build_agent(agent_settings):
    agent = build_agent(settings=agent_settings)
    assert agent is not None


@pytest.mark.usefixtures("seed_test_data")
def test_agent_answers_simple_question(agent_settings):
    agent = build_agent(settings=agent_settings)
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "How many rows are in public.artists?"}]}
    )
    messages = result["messages"]
    final = messages[-1]
    content = final.content if hasattr(final, "content") else str(final)
    assert "3" in content
