"""Types as contracts (ADR-0162, section 5): mypy over the modules listed in pyproject.toml ([tool.mypy] files).
A module that moves to the API or is written anew joins the list."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_typed_modules_pass_mypy():
    found = subprocess.run(
        [sys.executable, "-m", "mypy", "--no-incremental", "--cache-dir=/tmp/kindly-mypy"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.returncode == 0, found.stdout[-3000:] + found.stderr[-1500:]
