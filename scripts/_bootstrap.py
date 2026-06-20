"""Re-run the script with the project venv Python when available."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "bin" / "python3"


def use_project_venv() -> None:
    if not VENV_PYTHON.is_file():
        return
    if Path(sys.prefix).resolve() == VENV_DIR.resolve():
        return
    os.execv(VENV_PYTHON, [str(VENV_PYTHON), *sys.argv])
