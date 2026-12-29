"""Style and typical mistakes are checked by a program (ADR-0162, section 5): Ruff, as configured in pyproject.toml.
Fix with ``ruff check --fix`` and ``ruff format``; never format by hand."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _ruff(*args):
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args, "src", "tests"], cwd=ROOT, capture_output=True, text=True, check=False
    )


def test_the_code_passes_the_linter():
    found = _ruff("check", "--no-cache")
    assert found.returncode == 0, found.stdout[-3000:] + found.stderr[-1000:]


def test_the_code_is_formatted():
    found = _ruff("format", "--check", "--no-cache")
    assert found.returncode == 0, "run `ruff format`:\n" + found.stdout[-3000:] + found.stderr[-1000:]
