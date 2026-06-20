"""DB and SQL tool tests — no GOOGLE_API_KEY required."""

import pytest

from postgres_agent.db import (
    get_sample_rows,
    get_table_columns,
    is_read_only_query,
    list_tables,
    verify_connection,
)
from postgres_agent.tools import create_sql_tools


class FakeModel:
    """Stub LLM for sql_db_query_checker — no API key needed."""

    def invoke(self, prompt: str):
        class Response:
            text = prompt.split("SQL Query: ")[-1].strip()

        return Response()


@pytest.mark.usefixtures("seed_test_data")
def test_verify_connection(db_settings):
    version = verify_connection(db_settings)
    assert "PostgreSQL" in version


@pytest.mark.usefixtures("seed_test_data")
def test_list_tables(db_settings):
    tables = list_tables(db_settings)
    assert ("public", "artists") in tables


@pytest.mark.usefixtures("seed_test_data")
def test_get_table_columns(db_settings):
    columns = get_table_columns("public", "artists", db_settings)
    names = [c["column_name"] for c in columns]
    assert "id" in names
    assert "name" in names


@pytest.mark.usefixtures("seed_test_data")
def test_get_sample_rows(db_settings):
    col_names, rows = get_sample_rows("public", "artists", settings=db_settings)
    assert "name" in col_names
    assert len(rows) == 3


def test_is_read_only_query_blocks_dml():
    assert is_read_only_query("SELECT 1")
    assert not is_read_only_query("DELETE FROM artists")


@pytest.mark.usefixtures("seed_test_data")
def test_sql_tools(db_settings):
    tools = create_sql_tools(FakeModel(), db_settings)
    by_name = {t.name: t for t in tools}

    tables = by_name["sql_db_list_tables"].invoke({})
    assert "public.artists" in tables

    schema = by_name["sql_db_schema"].invoke({"table_names": "public.artists"})
    assert "CREATE TABLE" in schema
    assert "Alice" in schema

    blocked = by_name["sql_db_query"].invoke({"query": "DELETE FROM artists"})
    assert "Only read-only" in blocked

    result = by_name["sql_db_query"].invoke(
        {"query": "SELECT COUNT(*) FROM public.artists"}
    )
    assert "3" in result

    checked = by_name["sql_db_query_checker"].invoke(
        {"query": "SELECT COUNT(*) FROM public.artists"}
    )
    assert "SELECT COUNT(*)" in checked
