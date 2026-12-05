#!/usr/bin/env python3
"""Harbor verifier for a click feature task (SWE-bench style grading).

reward = 0.0  if ANY pass_to_pass test is not passing
         1.0  if every fail_to_pass test passes
         else  (#passing fail_to_pass) / (#fail_to_pass)

Paths are overridable through env vars so the *same* script can be
exercised outside Docker (APP_DIR, TESTS_DIR, LOG_DIR).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TESTS = Path(os.environ.get("TESTS_DIR", "/tests")).resolve()
APP = Path(os.environ.get("APP_DIR", os.getcwd())).resolve()
LOGS = Path(os.environ.get("LOG_DIR", "/logs/verifier")).resolve()


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    f2p = json.loads((TESTS / "fail_to_pass.json").read_text())
    p2p = json.loads((TESTS / "pass_to_pass.json").read_text())
    base = (TESTS / "base_commit.txt").read_text().strip()

    # Restore the pristine upstream test-suite so existing tests cannot be
    # weakened, then drop in the hidden feature tests.
    subprocess.run(["git", "checkout", "-q", base, "--", "tests"], cwd=APP, check=False)
    for f in TESTS.glob("test_feature_*.py"):
        shutil.copy(f, APP / "tests" / f.name)

    report = LOGS / "report.json"
    if report.exists():
        report.unlink()
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(TESTS), env.get("PYTHONPATH")]))
    env["REPORT_PATH"] = str(report)
    with open(LOGS / "pytest.log", "w") as log:
        subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-p", "reporter",
             "-p", "no:cacheprovider", "-q"],
            cwd=APP, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
    if not report.exists():
        print("verifier crashed: no report produced", file=sys.stderr)
        return 1  # no reward file -> null reward (environment crash)

    results = json.loads(report.read_text())
    ok = lambda t: results.get(t) == "passed"
    f2p_pass = [t for t in f2p if ok(t)]
    p2p_fail = [t for t in p2p if not ok(t)]
    if p2p_fail:
        reward = 0.0
    else:
        reward = len(f2p_pass) / len(f2p)
    (LOGS / "reward.txt").write_text(f"{reward}\n")
    (LOGS / "reward_details.json").write_text(json.dumps({
        "reward": reward,
        "fail_to_pass": {"passed": len(f2p_pass), "total": len(f2p),
                         "failing": [t for t in f2p if not ok(t)]},
        "pass_to_pass": {"passed": len(p2p) - len(p2p_fail), "total": len(p2p),
                         "regressions": p2p_fail[:50]},
    }, indent=2))
    print(f"reward={reward} f2p={len(f2p_pass)}/{len(f2p)} regressions={len(p2p_fail)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
