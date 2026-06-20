#!/usr/bin/env python3
"""Run the SQL agent on a natural-language question."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts._bootstrap import use_project_venv

use_project_venv()

try:
    from postgres_agent.cli import run_main
except ModuleNotFoundError as exc:
    print(
        "Missing dependencies. Create the venv and install the project:\n"
        "  python3 -m venv .venv\n"
        "  source .venv/bin/activate\n"
        "  pip install -e .\n",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc

if __name__ == "__main__":
    raise SystemExit(run_main())
