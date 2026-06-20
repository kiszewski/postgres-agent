from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg import sql

from postgres_agent.config import Settings, get_settings


@contextmanager
def get_connection(settings: Settings | None = None):
    settings = settings or get_settings()
    conn = psycopg.connect(settings.connection_url)
    try:
        yield conn
    finally:
        conn.close()


def verify_connection(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
    return version


def list_tables(settings: Settings | None = None) -> list[tuple[str, str]]:
    """Return (schema, table) pairs for allowed schemas/tables."""
    settings = settings or get_settings()
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_schema = ANY(%s)
                  AND table_type = 'BASE TABLE'
                ORDER BY table_schema, table_name
                """,
                (settings.allowed_schemas,),
            )
            rows = cur.fetchall()

    if settings.allowed_tables is not None:
        allowed = set(settings.allowed_tables)
        rows = [(s, t) for s, t in rows if t in allowed]

    return rows


def format_table_name(schema: str, table: str) -> str:
    return f"{schema}.{table}"


def parse_table_name(
    name: str, default_schema: str
) -> tuple[str, str] | None:
    name = name.strip()
    if not name:
        return None
    if "." in name:
        schema, table = name.split(".", 1)
        return schema.strip(), table.strip()
    return default_schema, name


def get_valid_tables(settings: Settings | None = None) -> set[str]:
    settings = settings or get_settings()
    return {
        format_table_name(schema, table)
        for schema, table in list_tables(settings)
    }


def get_table_columns(
    schema: str, table: str, settings: Settings | None = None
) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position
                """,
                (schema, table),
            )
            return [
                {
                    "column_name": row[0],
                    "data_type": row[1],
                    "is_nullable": row[2],
                    "column_default": row[3],
                }
                for row in cur.fetchall()
            ]


def get_table_constraints(
    schema: str, table: str, settings: Settings | None = None
) -> list[str]:
    settings = settings or get_settings()
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT tc.constraint_type, kcu.column_name,
                       ccu.table_schema AS foreign_table_schema,
                       ccu.table_name AS foreign_table_name,
                       ccu.column_name AS foreign_column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_name = kcu.constraint_name
                 AND tc.table_schema = kcu.table_schema
                LEFT JOIN information_schema.constraint_column_usage ccu
                  ON tc.constraint_name = ccu.constraint_name
                 AND tc.table_schema = ccu.table_schema
                WHERE tc.table_schema = %s AND tc.table_name = %s
                ORDER BY tc.constraint_type, kcu.ordinal_position
                """,
                (schema, table),
            )
            lines = []
            for row in cur.fetchall():
                ctype, col, f_schema, f_table, f_col = row
                if ctype == "FOREIGN KEY" and f_table:
                    lines.append(
                        f"  FOREIGN KEY ({col}) "
                        f"REFERENCES {f_schema}.{f_table}({f_col})"
                    )
                elif ctype == "PRIMARY KEY":
                    lines.append(f"  PRIMARY KEY ({col})")
                elif ctype == "UNIQUE":
                    lines.append(f"  UNIQUE ({col})")
            return lines


def get_sample_rows(
    schema: str, table: str, limit: int = 3, settings: Settings | None = None
) -> tuple[list[str], list[tuple]]:
    settings = settings or get_settings()
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            query = sql.SQL("SELECT * FROM {}.{} LIMIT %s").format(
                sql.Identifier(schema),
                sql.Identifier(table),
            )
            cur.execute(query, (limit,))
            rows = cur.fetchall()
            col_names = [desc[0] for desc in cur.description] if cur.description else []
            return col_names, rows


def is_read_only_query(query: str) -> bool:
    """Reject DML/DDL; allow SELECT and WITH...SELECT."""
    stripped = query.strip().rstrip(";").strip()
    upper = stripped.upper()

    forbidden_prefixes = (
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "TRUNCATE",
        "CREATE",
        "GRANT",
        "REVOKE",
        "COPY",
        "CALL",
        "DO",
    )
    for prefix in forbidden_prefixes:
        if upper.startswith(prefix):
            return False

    if upper.startswith("SELECT") or upper.startswith("WITH"):
        return True

    return False
