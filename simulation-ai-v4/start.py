"""Render-compatible launcher for the Simulation AI Telegram bot.

Finds src/bot.py even if the repository files were uploaded one folder too deep,
then starts it with the project root on Python's import path.
"""
from pathlib import Path
import os
import sys

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__"}


def find_project_root():
    here = Path(__file__).resolve().parent
    candidates = [here]
    for path in here.rglob("bot.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.parent.name == "src" and (path.parent / "__init__.py").exists():
            candidates.append(path.parent.parent)
    for candidate in candidates:
        if (candidate / "src" / "bot.py").is_file() and (candidate / "src" / "__init__.py").is_file():
            return candidate
    raise SystemExit(
        "Could not find src/bot.py. Upload the CONTENTS of the ZIP to the "
        "GitHub repository root so that src/bot.py is at the repository root."
    )


project_root = find_project_root()
os.chdir(project_root)
sys.path.insert(0, str(project_root))
os.execv(sys.executable, [sys.executable, "-m", "src.bot"])
