"""CLI entry points for verify-db and run-agent commands."""

from postgres_agent.config import get_settings
from postgres_agent.db import (
    format_table_name,
    get_sample_rows,
    list_tables,
    verify_connection,
)


def verify_main() -> int:
    settings = get_settings()

    print("Connecting to PostgreSQL...")
    version = verify_connection(settings)
    print(f"Connected: {version}\n")

    tables = list_tables(settings)
    if not tables:
        print("No tables found in allowed schemas:", settings.allowed_schemas)
        return 1

    print(f"Allowed schemas: {', '.join(settings.allowed_schemas)}")
    print(f"Available tables ({len(tables)}):")
    for schema, table in tables:
        print(f"  - {format_table_name(schema, table)}")

    schema, table = tables[0]
    qualified = format_table_name(schema, table)
    print(f"\nSample from {qualified}:")
    try:
        col_names, rows = get_sample_rows(schema, table, limit=3, settings=settings)
        if col_names:
            print("\t" + "\t".join(col_names))
            for row in rows:
                print("\t" + "\t".join(str(x) for x in row))
        else:
            print("  (empty table)")
    except Exception as e:
        print(f"  Error fetching sample rows: {e}")

    return 0


def run_main() -> int:
    import argparse

    from langgraph.types import Command

    from postgres_agent.agent import build_agent

    parser = argparse.ArgumentParser(description="Run the PostgreSQL SQL agent")
    parser.add_argument(
        "question",
        nargs="?",
        help="Natural-language question (defaults to EXAMPLE_QUESTION env var)",
    )
    parser.add_argument(
        "--hitl",
        action="store_true",
        help="Enable human-in-the-loop review before executing SQL",
    )
    parser.add_argument(
        "--thread-id",
        default="1",
        help="Thread id for HITL checkpointing (default: 1)",
    )
    args = parser.parse_args()

    settings = get_settings()
    question = args.question or settings.example_question
    if not question:
        parser.error("Provide a question argument or set EXAMPLE_QUESTION in .env")

    agent = build_agent(hitl=args.hitl)
    config = {"configurable": {"thread_id": args.thread_id}} if args.hitl else None

    print(f"Question: {question}\n")
    interrupted = _stream_agent(agent, question, config)

    if interrupted and args.hitl:
        answer = input("\nApprove SQL execution? [y/N]: ").strip().lower()
        if answer in ("y", "yes"):
            stream = agent.stream_events(
                Command(resume={"decisions": [{"type": "approve"}]}),
                config,
                version="v3",
            )
            for kind, item in stream.interleave("messages", "tool_calls"):
                if kind == "messages":
                    for token in item.text:
                        print(token, end="", flush=True)
                elif kind == "tool_calls":
                    print(f"\nTool call: {item.tool_name}({item.input})")
        else:
            print("Query rejected.")
            return 0

    print()
    return 0


def _stream_agent(agent, question: str, config: dict | None = None) -> bool:
    kwargs: dict = {
        "input": {"messages": [{"role": "user", "content": question}]},
        "version": "v3",
    }
    if config:
        kwargs["config"] = config

    stream = agent.stream_events(**kwargs)
    interrupted = False

    for kind, item in stream.interleave("messages", "tool_calls"):
        if kind == "messages":
            for token in item.text:
                print(token, end="", flush=True)
        elif kind == "tool_calls":
            print(f"\nTool call: {item.tool_name}({item.input})")
            for delta in item.output_deltas:
                print(delta, end="", flush=True)
            print(f"\nTool result: {item.output}")

    if stream.interrupted:
        interrupted = True
        print("\nINTERRUPTED:")
        interrupt = stream.interrupts[0]
        for request in interrupt.value["action_requests"]:
            print(request["description"])

    return interrupted
