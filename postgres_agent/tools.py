from langchain.tools import tool
from langchain_core.language_models import BaseChatModel

from postgres_agent.config import Settings, get_settings
from postgres_agent.db import (
    format_table_name,
    get_connection,
    get_sample_rows,
    get_table_columns,
    get_table_constraints,
    get_valid_tables,
    is_read_only_query,
    list_tables,
    parse_table_name,
)
from postgres_agent.prompts import QUERY_CHECKER_TEMPLATE


def create_sql_tools(model: BaseChatModel, settings: Settings | None = None) -> list:
    """Create PostgreSQL SQL tools bound to the given model and settings."""
    settings = settings or get_settings()

    @tool
    def sql_db_list_tables() -> str:
        """Input is an empty string, output is a comma-separated list of tables in the database."""
        tables = list_tables(settings)
        return ", ".join(format_table_name(s, t) for s, t in tables)

    @tool
    def sql_db_schema(table_names: str) -> str:
        """Input to this tool is a comma-separated list of tables, output is the schema and sample rows for those tables.
        Be sure that the tables actually exist by calling sql_db_list_tables first!
        Example Input: schema.table1, schema.table2"""
        valid_tables = get_valid_tables(settings)
        results = []

        for raw_name in table_names.split(","):
            parsed = parse_table_name(raw_name, settings.default_schema)
            if parsed is None:
                continue
            schema, table = parsed
            qualified = format_table_name(schema, table)

            if qualified not in valid_tables:
                results.append(
                    f"Error: table_names {{{qualified!r}}} not found in database"
                )
                continue

            columns = get_table_columns(schema, table, settings)
            if not columns:
                results.append(f"-- Table {qualified} not found or has no columns")
                continue

            ddl_lines = [f'CREATE TABLE "{schema}"."{table}" (']
            col_defs = []
            for col in columns:
                nullable = "" if col["is_nullable"] == "YES" else " NOT NULL"
                default = (
                    f" DEFAULT {col['column_default']}"
                    if col["column_default"] is not None
                    else ""
                )
                col_defs.append(
                    f'  "{col["column_name"]}" {col["data_type"]}{nullable}{default}'
                )
            ddl_lines.append(",\n".join(col_defs))

            constraints = get_table_constraints(schema, table, settings)
            if constraints:
                ddl_lines.append(",\n" + ",\n".join(constraints))
            ddl_lines.append(")")
            results.append("\n".join(ddl_lines))

            try:
                col_names, rows = get_sample_rows(schema, table, settings=settings)
                if rows:
                    results.append(
                        f"/*\n3 rows from {qualified} table:\n"
                        + "\t".join(col_names)
                        + "\n"
                        + "\n".join("\t".join(str(x) for x in row) for row in rows)
                        + "\n*/"
                    )
            except Exception as e:
                results.append(f"Error fetching sample rows: {e}")

        return "\n\n".join(results)

    @tool
    def sql_db_query(query: str) -> str:
        """Input to this tool is a detailed and correct SQL query, output is a result from the database.
        If the query is not correct, an error message will be returned.
        If an error is returned, rewrite the query, check the query, and try again.
        If you encounter an issue with Unknown column in field list, use sql_db_schema to query the correct table fields."""
        if not is_read_only_query(query):
            return "Error: Only read-only SELECT queries are allowed."

        try:
            with get_connection(settings) as conn:
                with conn.cursor() as cur:
                    cur.execute(query)
                    res = cur.fetchall()
                    return str(res)
        except Exception as e:
            return f"Error: {e}"

    @tool
    def sql_db_query_checker(query: str) -> str:
        """Use this tool to double check if your query is correct before executing it.
        Always use this tool before executing a query with sql_db_query!"""
        trigger_prompt = QUERY_CHECKER_TEMPLATE.format(query=query)
        response = model.invoke(trigger_prompt)
        return response.text.strip()

    return [sql_db_list_tables, sql_db_schema, sql_db_query, sql_db_query_checker]
