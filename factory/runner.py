"""Run the pytest suite of a worktree and return {nodeid: outcome}."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TEMPLATES = Path(__file__).parent / "templates"
PYTHON = os.environ.get("FACTORY_PYTHON", sys.executable)


def pytest_env(worktree: Path, report: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(worktree / "src"), str(TEMPLATES)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    )
    env["REPORT_PATH"] = str(report)
    return env


def assert_uses_worktree(worktree: Path) -> None:
    """Guard against silently testing a different click than the worktree's."""
    env = pytest_env(worktree, worktree / ".report-unused")
    out = subprocess.run([PYTHON, "-c", "import click;print(click.__file__)"],
                         env=env, capture_output=True, text=True, cwd=worktree)
    if str(worktree / "src") not in out.stdout:
        raise RuntimeError(f"click is imported from {out.stdout.strip()!r}, not {worktree}/src")


def run_suite(worktree: Path, report: Path, log: Path, targets=("tests",),
              extra_tests: list[Path] | None = None, timeout: int = 1800) -> dict[str, str]:
    for f in extra_tests or []:
        shutil.copy(f, worktree / "tests" / f.name)
    if report.exists():
        report.unlink()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as fh:
        subprocess.run(
            [PYTHON, "-m", "pytest", *targets, "-p", "reporter", "-p", "no:cacheprovider", "-q"],
            cwd=worktree, env=pytest_env(worktree, report), stdout=fh,
            stderr=subprocess.STDOUT, timeout=timeout,
        )
    return json.loads(report.read_text()) if report.exists() else {}
