# postgres-agent

A LangChain SQL agent that answers natural-language questions against a PostgreSQL database. Based on the [LangChain SQL agent tutorial](docs/start.md), adapted for Postgres with environment-driven configuration.

## Prerequisites

- Python 3.11+
- A PostgreSQL database (read-only role recommended)
- A Google Gemini API key

## Setup

This project uses `python3` (there is no `python` shim on many Linux systems).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[studio]"
cp .env.example .env
# Edit .env with your DATABASE_URL and GOOGLE_API_KEY
```

After install, use the CLI commands below (`verify-db`, `run-agent`) or run scripts directly with `python3`.

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes* | PostgreSQL connection string |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Yes* | Alternative to `DATABASE_URL` |
| `PGSCHEMA` | No | Comma-separated schema allowlist (default: `public`) |
| `PGTABLE_ALLOWLIST` | No | Comma-separated table names to expose |
| `GOOGLE_API_KEY` | Yes | Google Gemini API key |
| `GOOGLE_MODEL` | No | Model id (default: `gemma-4-31b-it`) |
| `AGENT_TOP_K` | No | Max rows per query (default: `5`) |
| `EXAMPLE_QUESTION` | No | Default question for `run_agent.py` |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` | No | Optional LangSmith tracing |

\* Provide either `DATABASE_URL` or all `PG*` variables.

## Running tests

Integration tests use a disposable Postgres container on **port 5499** (your existing database on 5433 is not touched). **No `GOOGLE_API_KEY` is required** for the default test suite — SQL tools use a stub LLM.

```bash
chmod +x scripts/test_db_up.sh scripts/test_db_down.sh
./scripts/test_db_up.sh
pip install -e ".[dev]"
pytest tests/ -v
./scripts/test_db_down.sh
```

Optional live agent tests (need a real `GOOGLE_API_KEY`):

```bash
export GOOGLE_API_KEY=your-key
pytest tests/test_agent.py -v
```

## Verify database connection

```bash
verify-db
# or: python3 scripts/verify_db.py
# or: ./scripts/verify_db.py
```

This prints available `schema.table` names and a sample row from the first table.

## Run the agent

```bash
# Ask a question
run-agent "List all tables in the database"

# Use default question from EXAMPLE_QUESTION env var
run-agent

# Human-in-the-loop: pause before executing SQL
run-agent --hitl "How many rows are in public.my_table?"
```

Good first questions for any schema:

- "What tables are available?"
- "Describe the schema of schema.table_name"
- "How many rows are in schema.table_name?"

## LangGraph Studio

```bash
langgraph dev
```

Open the Studio UI and chat with the agent. Configuration is in `langgraph.json`; the agent is exported from `sql_agent.py`.

## Security

- Use a **read-only** Postgres role for the agent connection.
- The agent blocks DML/DDL statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, etc.) at the tool layer.
- Restrict exposure with `PGSCHEMA` and `PGTABLE_ALLOWLIST` if the database contains sensitive tables.

## Project layout

```
postgres_agent/   # Core library (config, db, tools, agent)
sql_agent.py      # LangGraph Studio entry point
scripts/          # CLI utilities
docs/start.md     # Original LangChain tutorial reference
```
